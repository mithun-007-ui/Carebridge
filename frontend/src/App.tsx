import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { CareProvider } from './context/CareContext';
import { CarePlanPage } from './pages/CarePlanPage';
import { DashboardPage } from './pages/DashboardPage';
import { FamilyPage } from './pages/FamilyPage';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { MedicationsPage } from './pages/MedicationsPage';
import { ProcessingPage } from './pages/ProcessingPage';
import { RecoveryPage } from './pages/RecoveryPage';
import { SettingsPage } from './pages/SettingsPage';
import { UploadPage } from './pages/UploadPage';
import { VerificationPage } from './pages/VerificationPage';
import { VoicePage } from './pages/VoicePage';

export function App() {
  return (
    <BrowserRouter>
      <CareProvider>
        <Layout>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/upload" element={<UploadPage />} />
            <Route path="/processing" element={<ProcessingPage />} />
            <Route path="/verification" element={<VerificationPage />} />
            <Route path="/care-plan" element={<CarePlanPage />} />
            <Route path="/medications" element={<MedicationsPage />} />
            <Route path="/recovery" element={<RecoveryPage />} />
            <Route path="/voice" element={<VoicePage />} />
            <Route path="/family" element={<FamilyPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </CareProvider>
    </BrowserRouter>
  );
}

export default App;

