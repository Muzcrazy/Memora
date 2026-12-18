import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import { Layout } from './components/Layout';
import { DashboardPage } from './pages/DashboardPage';
import { VaultPage } from './pages/VaultPage';
import { ResourceDetailPage } from './pages/ResourceDetailPage';
import { CollectionsPage } from './pages/CollectionsPage';
import { MemoryAIPage } from './pages/MemoryAIPage';
import { SettingsPage } from './pages/SettingsPage';
import { ShareCapturePage } from './pages/ShareCapturePage';

export const App: React.FC = () => {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/vault" element={<VaultPage />} />
            <Route path="/resources/:id" element={<ResourceDetailPage />} />
            <Route path="/collections" element={<CollectionsPage />} />
            <Route path="/memory-ai" element={<MemoryAIPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/share" element={<ShareCapturePage />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </ThemeProvider>
  );
};

export default App;
