import { useState } from "react";
import { useAuth } from "../../auth/AuthContext";
import Alert from "../../components/Alert";
import Footer from "../../components/Footer";
import Navbar from "../../components/Navbar";
import { api, errorMessage } from "../../lib/api";

export default function ProfilePage() {
  const { user, setUser } = useAuth();
  const [name, setName] = useState(user?.name || "");
  const [phone, setPhone] = useState(user?.phone || "");
  const [emailAlerts, setEmailAlerts] = useState(user?.email_alerts !== false);
  const [profileMsg, setProfileMsg] = useState("");
  const [profileErr, setProfileErr] = useState("");

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [pwMsg, setPwMsg] = useState("");
  const [pwErr, setPwErr] = useState("");

  async function saveProfile(e) {
    e.preventDefault();
    setProfileMsg("");
    setProfileErr("");
    try {
      const { data } = await api.patch("/auth/profile", {
        name: name.trim(),
        phone: phone.trim(),
        email_alerts: emailAlerts,
      });
      setUser(data.user);
      setProfileMsg("Profile settings saved.");
    } catch (err) {
      setProfileErr(errorMessage(err, "Unable to update profile."));
    }
  }

  async function savePassword(e) {
    e.preventDefault();
    setPwMsg("");
    setPwErr("");
    try {
      await api.post("/auth/change-password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setPwMsg("Password updated successfully.");
    } catch (err) {
      setPwErr(errorMessage(err, "Unable to update password."));
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-3xl px-5 py-10 space-y-6">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">My Profile &amp; Settings</h1>
          <p className="mt-1 text-sm text-slate-500">{user?.email}</p>
        </div>

        <form onSubmit={saveProfile} className="card space-y-4">
          <h2 className="text-lg font-bold text-slate-900">Account Details</h2>
          <Alert type="success" message={profileMsg} onClose={() => setProfileMsg("")} />
          <Alert type="error" message={profileErr} onClose={() => setProfileErr("")} />

          <div>
            <label className="label">Full Name</label>
            <input className="input" value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div>
            <label className="label">Phone Number</label>
            <input className="input" value={phone} onChange={(e) => setPhone(e.target.value)} />
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={emailAlerts}
              onChange={(e) => setEmailAlerts(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-brand"
            />
            Receive price-drop and alert email notifications
          </label>
          <button type="submit" className="btn-primary">Save Profile</button>
        </form>

        <form onSubmit={savePassword} className="card space-y-4">
          <h2 className="text-lg font-bold text-slate-900">Change Password</h2>
          <Alert type="success" message={pwMsg} onClose={() => setPwMsg("")} />
          <Alert type="error" message={pwErr} onClose={() => setPwErr("")} />

          <div>
            <label className="label">Current Password</label>
            <input
              type="password"
              className="input"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="label">New Password (min 8 characters)</label>
            <input
              type="password"
              className="input"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </div>
          <button type="submit" className="btn-secondary">Update Password</button>
        </form>
      </main>
      <Footer />
    </div>
  );
}
