import React from 'react';
import { Link } from 'react-router-dom';
import { FilePlus2, Sparkles } from 'lucide-react';
import { useCare } from '../context/CareContext';

export const EmptyPlanState: React.FC<{ title?: string }> = ({ title = 'No Care Plan Loaded Yet' }) => {
  const { loadDemo, loadingPlan } = useCare();

  return (
    <div className="max-w-2xl mx-auto my-8 bg-skycare-50 border border-skycare-200 rounded-2xl p-8 text-center shadow-soft space-y-5">
      <div className="w-14 h-14 mx-auto rounded-2xl bg-tealcare-600 text-white flex items-center justify-center">
        <FilePlus2 className="w-7 h-7" />
      </div>
      <h2 className="text-2xl font-extrabold text-navy-900">{title}</h2>
      <p className="text-base text-navy-700">
        Upload a hospital discharge summary (PDF, DOCX, Image, or Text) or explore one of our 3 synthetic clinical
        demo summaries right away.
      </p>
      <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
        <Link
          to="/upload"
          className="px-6 py-3.5 rounded-xl bg-tealcare-600 text-white font-bold text-base hover:bg-tealcare-700 shadow-sm"
        >
          Upload Discharge Summary
        </Link>
        <button
          type="button"
          disabled={loadingPlan}
          onClick={() => loadDemo('demo-diabetes')}
          className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white border border-tealcare-600 text-tealcare-700 font-bold text-base hover:bg-tealcare-50"
        >
          <Sparkles className="w-5 h-5" />
          {loadingPlan ? 'Loading Demo...' : 'Load Diabetes Demo'}
        </button>
      </div>
    </div>
  );
};

