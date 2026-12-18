import AppKit
import WebKit

class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    var window: NSWindow!
    var webView: WKWebView!
    var backendProcess: Process?
    let baseURL = URL(string: "http://127.0.0.1:8742")!

    func applicationDidFinishLaunching(_ notification: Notification) {
        setupMainMenu()
        setupWindow()
        ensureBackendRunning { [weak self] in
            DispatchQueue.main.async {
                guard let self = self else { return }
                self.webView.load(URLRequest(url: self.baseURL))
            }
        }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag {
            window.makeKeyAndOrderFront(nil)
        }
        return true
    }

    func applicationWillTerminate(_ notification: Notification) {
        if let proc = backendProcess, proc.isRunning {
            proc.terminate()
            proc.waitUntilExit()
        }
    }

    private func setupWindow() {
        let rect = NSRect(x: 0, y: 0, width: 1280, height: 840)
        window = NSWindow(
            contentRect: rect,
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "Memora"
        window.center()
        window.backgroundColor = NSColor(red: 5/255, green: 5/255, blue: 5/255, alpha: 1.0)
        window.titlebarAppearsTransparent = true

        let config = WKWebViewConfiguration()
        config.preferences.setValue(true, forKey: "developerExtrasEnabled")
        config.userContentController.add(self, name: "memoraNativePicker")
        webView = WKWebView(frame: rect, configuration: config)
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.setValue(false, forKey: "drawsBackground")

        window.contentView = webView
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    private func setupMainMenu() {
        let mainMenu = NSMenu()

        // App menu
        let appMenuItem = NSMenuItem()
        mainMenu.addItem(appMenuItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "About Memora", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(withTitle: "Quick Capture", action: #selector(triggerQuickCapture), keyEquivalent: "n")
        appMenu.addItem(withTitle: "Import Files...", action: #selector(openNativeFilePicker), keyEquivalent: "o")
        appMenu.addItem(withTitle: "Reload", action: #selector(reloadPage), keyEquivalent: "r")
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(withTitle: "Quit Memora", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appMenuItem.submenu = appMenu

        // Edit menu (standard Copy/Paste/Undo support in WKWebView)
        let editMenuItem = NSMenuItem()
        mainMenu.addItem(editMenuItem)
        let editMenu = NSMenu(title: "Edit")
        editMenu.addItem(withTitle: "Undo", action: Selector(("undo:")), keyEquivalent: "z")
        editMenu.addItem(withTitle: "Redo", action: Selector(("redo:")), keyEquivalent: "Z")
        editMenu.addItem(NSMenuItem.separator())
        editMenu.addItem(withTitle: "Cut", action: Selector(("cut:")), keyEquivalent: "x")
        editMenu.addItem(withTitle: "Copy", action: Selector(("copy:")), keyEquivalent: "c")
        editMenu.addItem(withTitle: "Paste", action: Selector(("paste:")), keyEquivalent: "v")
        editMenu.addItem(withTitle: "Select All", action: Selector(("selectAll:")), keyEquivalent: "a")
        editMenuItem.submenu = editMenu

        // Window menu
        let winMenuItem = NSMenuItem()
        mainMenu.addItem(winMenuItem)
        let winMenu = NSMenu(title: "Window")
        winMenu.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        winMenu.addItem(withTitle: "Zoom", action: #selector(NSWindow.performZoom(_:)), keyEquivalent: "")
        winMenuItem.submenu = winMenu

        NSApp.mainMenu = mainMenu
    }

    @objc private func reloadPage() {
        webView.reload()
    }

    @objc private func triggerQuickCapture() {
        webView.evaluateJavaScript("window.dispatchEvent(new CustomEvent('memora:open-capture'));", completionHandler: nil)
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        if message.name == "memoraNativePicker" {
            openNativeFilePicker()
        }
    }

    @objc private func openNativeFilePicker() {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = true
        panel.prompt = "Import to Memora"

        panel.beginSheetModal(for: window) { [weak self] response in
            guard let self = self, response == .OK, !panel.urls.isEmpty else { return }
            self.uploadSecurityScopedURLs(panel.urls)
        }
    }

    private func uploadSecurityScopedURLs(_ urls: [URL]) {
        DispatchQueue.global(qos: .userInitiated).async {
            let boundary = "MemoraBoundary-\(UUID().uuidString)"
            var body = Data()
            var importedCount = 0

            for url in urls {
                let accessed = url.startAccessingSecurityScopedResource()
                defer {
                    if accessed { url.stopAccessingSecurityScopedResource() }
                }
                guard let fileData = try? Data(contentsOf: url) else { continue }
                let filename = url.lastPathComponent
                body.append("--\(boundary)\r\n".data(using: .utf8)!)
                body.append("Content-Disposition: form-data; name=\"files\"; filename=\"\(filename)\"\r\n".data(using: .utf8)!)
                body.append("Content-Type: application/octet-stream\r\n\r\n".data(using: .utf8)!)
                body.append(fileData)
                body.append("\r\n".data(using: .utf8)!)
                importedCount += 1
            }

            guard importedCount > 0 else { return }
            body.append("--\(boundary)--\r\n".data(using: .utf8)!)

            var req = URLRequest(url: self.baseURL.appendingPathComponent("api/files/upload"))
            req.httpMethod = "POST"
            req.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
            req.httpBody = body

            URLSession.shared.dataTask(with: req) { _, resp, _ in
                if let http = resp as? HTTPURLResponse, http.statusCode == 200 {
                    DispatchQueue.main.async {
                        self.webView.load(URLRequest(url: self.baseURL.appendingPathComponent("vault")))
                    }
                }
            }.resume()
        }
    }

    // Open external URLs in user's default browser
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let url = navigationAction.request.url {
            let host = url.host ?? ""
            if host != "127.0.0.1" && host != "localhost" && (url.scheme == "http" || url.scheme == "https") {
                NSWorkspace.shared.open(url)
                decisionHandler(.cancel)
                return
            }
        }
        decisionHandler(.allow)
    }

    private func isBackendHealthy() -> Bool {
        guard let healthURL = URL(string: "http://127.0.0.1:8742/api/health") else { return false }
        var req = URLRequest(url: healthURL)
        req.timeoutInterval = 1.0
        let sem = DispatchSemaphore(value: 0)
        var ok = false
        URLSession.shared.dataTask(with: req) { _, resp, _ in
            if let http = resp as? HTTPURLResponse, http.statusCode == 200 {
                ok = true
            }
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + 1.5)
        return ok
    }

    private func resolveProjectRoot() -> String {
        if let envHome = ProcessInfo.processInfo.environment["MEMORA_HOME"], !envHome.isEmpty {
            return envHome
        }
        if let resPath = Bundle.main.resourcePath,
           FileManager.default.fileExists(atPath: resPath + "/backend/.venv/bin/uvicorn") {
            return resPath
        }
        if let infoRoot = Bundle.main.object(forInfoDictionaryKey: "MemoraProjectRoot") as? String,
           FileManager.default.fileExists(atPath: infoRoot + "/backend/.venv/bin/uvicorn") {
            return infoRoot
        }
        return FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".memora/app").path
    }

    private func ensureBackendRunning(completion: @escaping () -> Void) {
        DispatchQueue.global(qos: .userInitiated).async {
            if self.isBackendHealthy() {
                completion()
                return
            }

            let proc = Process()
            var env = ProcessInfo.processInfo.environment
            if env["MEMORA_APP_VERSION"] == nil,
               let bundleVersion = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String,
               !bundleVersion.isEmpty {
                env["MEMORA_APP_VERSION"] = bundleVersion
            }
            proc.environment = env
            if let resPath = Bundle.main.resourcePath,
               FileManager.default.fileExists(atPath: resPath + "/memora-backend/memora-backend") {
                let exePath = resPath + "/memora-backend/memora-backend"
                proc.executableURL = URL(fileURLWithPath: exePath)
                proc.arguments = []
                proc.currentDirectoryURL = URL(fileURLWithPath: resPath + "/memora-backend")
            } else {
                let root = self.resolveProjectRoot()
                let backendDir = root + "/backend"
                let uvicornPath = backendDir + "/.venv/bin/uvicorn"
                proc.executableURL = URL(fileURLWithPath: uvicornPath)
                proc.arguments = ["app.main:app", "--host", "127.0.0.1", "--port", "8742"]
                proc.currentDirectoryURL = URL(fileURLWithPath: backendDir)
            }

            do {
                try proc.run()
                self.backendProcess = proc
            } catch {
                DispatchQueue.main.async {
                    let alert = NSAlert()
                    alert.messageText = "Failed to start Memora backend"
                    alert.informativeText = "Could not launch Memora backend: \(error.localizedDescription)"
                    alert.runModal()
                }
                return
            }

            for _ in 0..<40 {
                if self.isBackendHealthy() {
                    completion()
                    return
                }
                Thread.sleep(forTimeInterval: 0.25)
            }
            completion()
        }
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
