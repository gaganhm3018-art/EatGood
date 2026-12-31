/**
 * Status-only screen shown to pending, rejected, or removed residents.
 * No menus, ratings, complaints, or dashboard data are visible until approved.
 */

import { useState } from "react";
import { Clock, LogOut, RefreshCw, ShieldAlert, UserX } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { BrandLogo, StatusBadge } from "../components/ui";
import { useAuth } from "../context/AuthContext";

const STATUS_CONTENT = {
  pending: {
    icon: Clock,
    iconColor: "bg-amber-100 text-amber-700",
    title: "Waiting for owner approval",
    message:
      "Your request to join has been sent. Once your PG owner approves your account, you will be able to view the weekly menu, rate meals, and raise complaints.",
  },
  rejected: {
    icon: ShieldAlert,
    iconColor: "bg-rose-100 text-rose-700",
    title: "Request not approved",
    message:
      "Your sign-up request was declined by the PG owner. If this seems like a mistake, please contact your owner with your room number and email.",
  },
  removed: {
    icon: UserX,
    iconColor: "bg-stone-200 text-stone-700",
    title: "Access removed",
    message:
      "Your account has been removed from this PG. You no longer have access to menus, meal ratings, or complaints. Contact your owner if you need access restored.",
  },
};

export default function StatusPage() {
  const { user, refreshUser, logout } = useAuth();
  const navigate = useNavigate();
  const [checking, setChecking] = useState(false);

  if (!user) return null;

  const info = STATUS_CONTENT[user.status] || STATUS_CONTENT.pending;
  const Icon = info.icon;

  const handleCheckStatus = async () => {
    setChecking(true);
    const updated = await refreshUser();
    setChecking(false);
    if (updated && updated.status === "active") {
      navigate(updated.role === "owner" ? "/owner" : "/resident");
    }
  };

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        <div className="flex justify-center">
          <BrandLogo />
        </div>

        <div className="card space-y-4 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-opacity-90">
            <span
              className={`flex h-14 w-14 items-center justify-center rounded-2xl ${info.iconColor}`}
            >
              <Icon className="h-7 w-7" />
            </span>
          </div>

          <div className="space-y-1.5">
            <StatusBadge status={user.status} />
            <h1 className="text-xl font-bold text-stone-900">{info.title}</h1>
            <p className="text-sm text-stone-600">{info.message}</p>
          </div>

          <div className="rounded-xl bg-stone-50 p-3.5 text-left text-xs text-stone-600 space-y-1">
            <p>
              <span className="font-semibold text-stone-800">Name:</span> {user.name}
            </p>
            {user.room_number && (
              <p>
                <span className="font-semibold text-stone-800">Room:</span>{" "}
                {user.room_number}
              </p>
            )}
            <p>
              <span className="font-semibold text-stone-800">PG:</span>{" "}
              {user.pg?.name || "—"}
            </p>
            <p>
              <span className="font-semibold text-stone-800">Email:</span> {user.email}
            </p>
          </div>

          <div className="flex flex-col gap-2 sm:flex-row">
            <button
              onClick={handleCheckStatus}
              disabled={checking}
              className="btn-primary flex-1"
            >
              <RefreshCw className={`h-4 w-4 ${checking ? "animate-spin" : ""}`} />
              <span>{checking ? "Checking..." : "Check status"}</span>
            </button>
            <button onClick={handleLogout} className="btn-secondary flex-1">
              <LogOut className="h-4 w-4" />
              <span>Sign out</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
