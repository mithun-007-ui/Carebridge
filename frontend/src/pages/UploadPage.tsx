import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileText, Sparkles, UploadCloud, AlertCircle } from 'lucide-react';
import { api } from '../api/client';
import { useCare } from '../context/CareContext';
import { DemoSample } from '../types/carebridge';

export const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const { setActiveBundle, loadDemo, notify } = useCare();
  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [rawText, setRawText] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [samples, setSamples] = useState<DemoSample[]>([]);

  useEffect(() => {
    api
      .getDemoSamples()
      .then((res) => setSamples(res.samples))
      .catch(() => {});
  }, []);

  const handleFile = (f: File) => {
    setErrorMsg(null);
    setSelectedFile(f);
  };

  const handleProcess = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (!selectedFile && !rawText.trim()) {
      setErrorMsg('Please drop a discharge file (PDF, Image, DOCX, TXT) or paste the discharge summary text.');
      return;
    }

    setSubmitting(true);
    try {
      const bundle = await api.uploadDocument(selectedFile, rawText);
      setActiveBundle(bundle);
      notify('success', 'Discharge summary extracted and verified!');
      navigate('/processing');
    } catch (err: any) {
      const msg = err?.message || 'Could not process document.';
      setErrorMsg(msg);
      notify('error', msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleLoadSample = async (sampleId: string) => {
    setErrorMsg(null);
    setSubmitting(true);
    try {
      await loadDemo(sampleId);
      navigate('/processing');
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to load demo.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <div className="space-y-2">
        <h1 className="text-3xl font-extrabold text-navy-900">Upload Hospital Discharge Summary</h1>
        <p className="text-base text-navy-700">
          Upload a PDF, photo/image, Word (.docx), or text document. CAREBRIDGE AI extracts instructions, converts
          them to simple Class 8 English, and runs a 10-point Medical Fidelity Check.
        </p>
      </div>

      {errorMsg && (
        <div className="rounded-2xl border-2 border-red-400 bg-red-50 p-4 flex items-start gap-3 text-red-900">
          <AlertCircle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
          <div className="text-sm font-semibold">{errorMsg}</div>
        </div>
      )}

      <form onSubmit={handleProcess} className="grid lg:grid-cols-12 gap-6">
        {/* Drag and Drop Area */}
        <div className="lg:col-span-6 space-y-4">
          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              if (e.dataTransfer.files?.[0]) handleFile(e.dataTransfer.files[0]);
            }}
            className={`flex flex-col items-center justify-center text-center rounded-3xl border-2 border-dashed p-8 min-h-[260px] cursor-pointer transition ${
              dragOver
                ? 'border-tealcare-600 bg-tealcare-50'
                : 'border-slate-300 bg-skycare-50/50 hover:border-tealcare-600'
            }`}
          >
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.webp,.docx,.txt"
              className="hidden"
              onChange={(e) => {
                if (e.target.files?.[0]) handleFile(e.target.files[0]);
              }}
            />
            <div className="w-14 h-14 rounded-2xl bg-tealcare-600 text-white flex items-center justify-center mb-4">
              <UploadCloud className="w-7 h-7" />
            </div>
            <div className="text-base sm:text-lg font-extrabold text-navy-900 break-words max-w-full">
              {selectedFile ? selectedFile.name : 'Drag & drop discharge summary here'}
            </div>
            <p className="text-sm text-navy-700 mt-1">
              Supports PDF, PNG/JPG images, DOCX, or TXT files
            </p>
            <span className="mt-4 px-4 py-2 rounded-xl bg-white border border-slate-300 text-sm font-bold text-navy-900">
              Browse Files
            </span>
          </label>
        </div>

        {/* Or Paste Text */}
        <div className="lg:col-span-6 flex flex-col justify-between bg-white border border-slate-200 rounded-3xl p-6 shadow-soft space-y-4">
          <div>
            <div className="flex items-center gap-2 font-extrabold text-navy-900 mb-2">
              <FileText className="w-5 h-5 text-tealcare-600" />
              Or Paste Discharge Summary Text
            </div>
            <textarea
              rows={8}
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              placeholder={`Patient Name: ...\nPrimary Diagnosis: ...\nDischarge Medications:\n1. Tab. Paracetamol 650 mg - 1 tab BD PC for 3 days.`}
              className="w-full rounded-2xl border border-slate-300 p-4 text-sm font-mono focus:border-tealcare-600"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-4 rounded-2xl bg-tealcare-600 text-white font-extrabold text-base hover:bg-tealcare-700 transition shadow-sm disabled:opacity-60"
          >
            {submitting ? 'Extracting & Running Fidelity Engine...' : 'Process Discharge Summary'}
          </button>
        </div>
      </form>

      {/* Synthetic Demo Samples */}
      <div className="rounded-3xl border border-skycare-200 bg-skycare-50 p-6 sm:p-7 space-y-4">
        <div className="flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-tealcare-700" />
          <h2 className="text-xl font-extrabold text-navy-900">Or Select a Synthetic Hospital Demo Summary</h2>
        </div>
        <div className="grid md:grid-cols-3 gap-4">
          {samples.map((s) => (
            <div key={s.id} className="rounded-2xl bg-white border border-slate-200 p-5 flex flex-col justify-between gap-4">
              <div>
                <span className="text-[11px] font-extrabold uppercase tracking-wider text-amber-800 bg-amber-100 px-2.5 py-1 rounded-full">
                  {s.badge}
                </span>
                <h3 className="text-lg font-extrabold text-navy-900 mt-3">{s.title}</h3>
                <p className="text-xs font-bold text-tealcare-700 mt-0.5">{s.category}</p>
                <p className="text-sm text-navy-700 mt-2">{s.short_description}</p>
              </div>
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleLoadSample(s.id)}
                className="w-full py-2.5 rounded-xl bg-navy-900 text-white font-bold text-sm hover:bg-navy-800"
              >
                Process This Demo
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

