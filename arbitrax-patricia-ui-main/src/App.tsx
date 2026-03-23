
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./lib/auth-context";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AdminRoute } from "./components/AdminRoute";
import { Layout } from "./components/Layout";

// Pages
import Dashboard from "./pages/Dashboard";
import Strategies from "./pages/Strategies";
import TradeLogs from "./pages/TradeLogs";
import Live from "./pages/Live";
import Performance from "./pages/Performance";
import Alerts from "./pages/Alerts";
import Account from "./pages/Account";
import Security from "./pages/Security";
import Permissions from "./pages/Permissions";
import Export from "./pages/Export";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import StrategyConfig from "./pages/StrategyConfig";
import Integrations from "./pages/Integrations";
import Notifications from "./pages/Notifications";
import Support from "./pages/Support";
import Docs from "./pages/Docs";
import FAQ from "./pages/FAQ";
import InvestorDashboard from "./pages/InvestorDashboard";
import InvestorReports from "./pages/InvestorReports";
import InvestorDocs from "./pages/InvestorDocs";
import Admin from "./pages/Admin";
import LogsViewer from "./pages/LogsViewer";
import Users from "./pages/Users";
import Audit from "./pages/Audit";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Welcome from "./pages/Welcome";
import NotFound from "./pages/NotFound";
import ErrorPage from "./pages/ErrorPage";

const queryClient = new QueryClient();

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <Toaster />
      <Sonner />
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            {/* Public Routes */}
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            
            {/* Protected Routes */}
            <Route path="/" element={<ProtectedRoute><Layout /></ProtectedRoute>}>
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="dashboard" element={<Dashboard />} />
              <Route path="strategies" element={<Strategies />} />
              <Route path="tradelogs" element={<TradeLogs />} />
              <Route path="live" element={<Live />} />
              <Route path="performance" element={<Performance />} />
              <Route path="alerts" element={<Alerts />} />
              <Route path="account" element={<Account />} />
              <Route path="security" element={<Security />} />
              <Route path="permissions" element={<Permissions />} />
              <Route path="export" element={<Export />} />
              <Route path="reports" element={<Reports />} />
              <Route path="settings" element={<Settings />} />
              <Route path="strategy-config" element={<StrategyConfig />} />
              <Route path="integrations" element={<Integrations />} />
              <Route path="notifications" element={<Notifications />} />
              <Route path="support" element={<Support />} />
              <Route path="docs" element={<Docs />} />
              <Route path="faq" element={<FAQ />} />
              <Route path="welcome" element={<Welcome />} />
              
              {/* Investor Routes */}
              <Route path="investor/dashboard" element={<InvestorDashboard />} />
              <Route path="investor/reports" element={<InvestorReports />} />
              <Route path="investor/docs" element={<InvestorDocs />} />
              
              {/* Admin Routes */}
              <Route path="admin" element={<AdminRoute><Admin /></AdminRoute>} />
              <Route path="admin/logs" element={<AdminRoute><LogsViewer /></AdminRoute>} />
              <Route path="admin/users" element={<AdminRoute><Users /></AdminRoute>} />
              <Route path="admin/audit" element={<AdminRoute><Audit /></AdminRoute>} />
            </Route>
            
            {/* Error Routes */}
            <Route path="/error" element={<ErrorPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
