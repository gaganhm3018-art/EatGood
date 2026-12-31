/**
 * Route guard enforcing authentication, approval status, and role separation.
 *
 * - Unauthenticated users -> /login
 * - Non-active users (pending, rejected, removed) -> /status ONLY
 * - Wrong role -> redirected to their own home page
 */

import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Spinner } from "./ui";

export function ProtectedRoute({ role, allowInactive = false, children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-canvas pt-24">
        <Spinner label="Checking your session..." />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  // Pending, rejected, or removed users can ONLY view the status screen
  if (!allowInactive && user.status !== "active") {
    return <Navigate to="/status" replace />;
  }

  if (role && user.role !== role) {
    return (
      <Navigate to={user.role === "owner" ? "/owner" : "/resident"} replace />
    );
  }

  return children;
}
