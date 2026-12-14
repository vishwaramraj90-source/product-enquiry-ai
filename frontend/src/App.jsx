
import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import AdminLayout from "./components/AdminLayout";

import Home from "./pages/Home";
import LoginPage from "./pages/admin/LoginPage";
import DashboardPage from "./pages/admin/DashboardPage";
import ProductsPage from "./pages/admin/ProductsPage";
import ProductFormPage from "./pages/admin/ProductFormPage";
import EnquiriesPage from "./pages/admin/EnquiriesPage";
import NotificationsPage from "./pages/admin/NotificationsPage";

function AppContent() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />

      <Route path="/admin/login" element={<LoginPage />} />

      <Route
        element={
          <ProtectedRoute>
            <AdminLayout />
          </ProtectedRoute>
        }
      >
        <Route
          path="/admin"
          element={<Navigate to="/admin/dashboard" replace />}
        />

        <Route path="/admin/dashboard" element={<DashboardPage />} />

        <Route path="/admin/products" element={<ProductsPage />} />

        <Route
          path="/admin/products/add"
          element={<ProductFormPage />}
        />

        <Route
          path="/admin/products/edit/:id"
          element={<ProductFormPage />}
        />

        <Route
          path="/admin/enquiries"
          element={<EnquiriesPage />}
        />

        <Route
          path="/admin/notifications"
          element={<NotificationsPage />}
        />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
