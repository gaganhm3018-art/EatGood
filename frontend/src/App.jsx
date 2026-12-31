import { Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { Spinner } from "./components/ui";
import { useAuth } from "./context/AuthContext";
import LoginPage from "./pages/LoginPage";
import OwnerHomePage from "./pages/OwnerHomePage";
import OwnerSignupPage from "./pages/OwnerSignupPage";
import ResidentHomePage from "./pages/ResidentHomePage";
import ResidentSignupPage from "./pages/ResidentSignupPage";
import StatusPage from "./pages/StatusPage";

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-canvas pt-24">
        <Spinner />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (user.status !== "active") return <Navigate to="/status" replace />;
  return <Navigate to={user.role === "owner" ? "/owner" : "/resident"} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<HomeRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/signup/owner" element={<OwnerSignupPage />} />
      <Route path="/signup/resident" element={<ResidentSignupPage />} />

      <Route
        path="/status"
        element={
          <ProtectedRoute allowInactive>
            <StatusPage />
          </ProtectedRoute>
        }
      />

      <Route
        path="/owner"
        element={
          <ProtectedRoute role="owner">
            <OwnerHomePage />
          </ProtectedRoute>
        }
      />

      <Route
        path="/resident"
        element={
          <ProtectedRoute role="resident">
            <ResidentHomePage />
          </ProtectedRoute>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
