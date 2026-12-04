import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock, Mail, Sparkles, UserCheck } from 'lucide-react';
import { api } from '../api/client';
import { useCare } from '../context/CareContext';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { setUser, loadDemo, notify } = useCare();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [role, setRole] = useState<'patient' | 'caregiver' | 'clinician'>('patient');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      if (mode === 'register') {
        const res = await api.register({
          email,
          password,
          full_name: fullName || 'Patient User',
          role,
          preferred_language: 'en',
        });
        setUser(res.user, res.access_token);
        notify('success', `Welcome to CAREBRIDGE AI, ${res.user.full_name}`);
      } else {
        const res = await api.login({ email, password });
        setUser(res.user, res.access_token);
        notify('success', `Signed in as ${res.user.full_name}`);
      }
      navigate('/dashboard');
    } catch (err: any) {
      notify('error', err?.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const handleDemoAccess = async () => {
    setLoading(true);
    try {
      await loadDemo('demo-diabetes');
      navigate('/dashboard');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-lg mx-auto my-8 bg-white border border-slate-200 rounded-3xl p-7 sm:p-9 shadow-soft space-y-6">
      <div className="text-center space-y-2">
        <div className="w-12 h-12 mx-auto rounded-2xl bg-tealcare-600 text-white flex items-center justify-center">
          <UserCheck className="w-6 h-6" />
        </div>
        <h1 className="text-2xl font-extrabold text-navy-900">
          {mode === 'login' ? 'Sign In to CAREBRIDGE AI' : 'Create Patient or Caregiver Account'}
        </h1>
        <p className="text-sm text-navy-700">
          Protect personal discharge records with authenticated access, or try synthetic demo mode.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-2 p-1 bg-slate-100 rounded-xl">
        <button
          type="button"
          onClick={() => setMode('login')}
          className={`py-2.5 rounded-lg text-sm font-bold ${
            mode === 'login' ? 'bg-white text-navy-900 shadow-sm' : 'text-navy-700'
          }`}
        >
          Sign In
        </button>
        <button
          type="button"
          onClick={() => setMode('register')}
          className={`py-2.5 rounded-lg text-sm font-bold ${
            mode === 'register' ? 'bg-white text-navy-900 shadow-sm' : 'text-navy-700'
          }`}
        >
          Create Account
        </button>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        {mode === 'register' && (
          <>
            <div>
              <label className="block text-sm font-bold text-navy-900 mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g., Lakshmi Narayanan"
                className="w-full px-4 py-3 rounded-xl border border-slate-300 text-base"
              />
            </div>
            <div>
              <label className="block text-sm font-bold text-navy-900 mb-1">Account Role</label>
              <select
                value={role}
                onChange={(e) => setRole(e.target.value as any)}
                className="w-full px-4 py-3 rounded-xl border border-slate-300 text-base bg-white"
              >
                <option value="patient">Patient</option>
                <option value="caregiver">Family Caregiver</option>
                <option value="clinician">Healthcare Reviewer</option>
              </select>
            </div>
          </>
        )}

        <div>
          <label className="block text-sm font-bold text-navy-900 mb-1">Email Address</label>
          <div className="relative">
            <Mail className="w-5 h-5 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full pl-11 pr-4 py-3 rounded-xl border border-slate-300 text-base"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-bold text-navy-900 mb-1">Password</label>
          <div className="relative">
            <Lock className="w-5 h-5 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 6 characters"
              className="w-full pl-11 pr-4 py-3 rounded-xl border border-slate-300 text-base"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full py-3.5 rounded-xl bg-tealcare-600 text-white font-extrabold text-base hover:bg-tealcare-700 transition"
        >
          {loading ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
        </button>
      </form>

      <div className="border-t border-slate-200 pt-4 text-center space-y-3">
        <p className="text-xs font-semibold text-slate-500">Exploring for a hackathon or clinical demo?</p>
        <button
          type="button"
          onClick={handleDemoAccess}
          disabled={loading}
          className="w-full inline-flex items-center justify-center gap-2 py-3 rounded-xl bg-skycare-50 border border-skycare-200 text-navy-900 font-bold text-sm hover:bg-skycare-100"
        >
          <Sparkles className="w-4 h-4 text-tealcare-700" />
          Continue in Synthetic Demo Mode (No Login Required)
        </button>
      </div>
    </div>
  );
};

