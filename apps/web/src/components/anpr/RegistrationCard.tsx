'use client';

import React from 'react';
import { Building2, MapPin } from 'lucide-react';
import { PlateResult } from '../../lib/anprTypes';

function Row({ label, value, muted }: { label: string; value: React.ReactNode; muted?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-2.5 border-b border-command-border last:border-0">
      <span className="text-[12px] text-command-muted shrink-0">{label}</span>
      <span className={`text-right text-[14px] ${muted ? 'text-command-muted' : 'text-command-text'}`}>{value}</span>
    </div>
  );
}

export function RegistrationCard({ plate }: { plate: PlateResult }) {
  const text = plate.candidate_text || plate.normalized_text || '';
  const format = plate.plate_format ?? null;
  const origin = format?.registration_origin ?? null;

  return (
    <section aria-label="Registration card" className="rounded-4xl bg-command-surface border border-command-border overflow-hidden">
      <div className="grid grid-cols-1 lg:grid-cols-12">
        {/* Plate + issuing authority (real public directory data) */}
        <div className="lg:col-span-12 p-6 lg:p-8 space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-[12px] text-command-muted">Registration card · {plate.plate_id}</p>
              <p className="mt-2 font-mono text-[34px] lg:text-[44px] leading-none tracking-[0.06em] text-command-text break-all">
                {text || '—'}
              </p>
              <p className="mt-2 text-[12px] text-command-muted">
                OCR reading, not human verified{plate.candidate_text ? ' · cleaned candidate' : ''}
              </p>
            </div>
            {origin && (
              <span className="px-4 py-2 rounded-full bg-brand text-white text-[13px] font-medium">
                {origin.state_name?.split(' (')[0] ?? origin.state_code} · {origin.rto_code}
              </span>
            )}
          </div>

          <div>
            <div className="flex items-center gap-2 text-command-text text-[15px] font-medium mb-1">
              <MapPin className="w-4 h-4 text-brand" />
              <span>Issuing authority</span>
            </div>
            {format?.pattern === 'STATE_SERIES' && origin ? (
              <div>
                <Row label="State / UT" value={origin.state_name ?? origin.state_code} />
                <Row label="RTO code" value={origin.rto_code} />
                <Row
                  label="RTO office"
                  value={origin.rto_in_table ? origin.rto_office ?? 'Not listed in source' : 'RTO not in table'}
                  muted={!origin.rto_in_table || !origin.rto_office}
                />
                {origin.rto_jurisdiction && <Row label="Jurisdiction" value={origin.rto_jurisdiction} />}
                {origin.rto_notes && <Row label="Notes" value={origin.rto_notes} muted />}
              </div>
            ) : format?.pattern === 'BH_SERIES' ? (
              <Row label="Series" value="Bharat (BH) series — not tied to a state RTO" />
            ) : (
              <p className="text-[13px] text-command-muted py-2">
                The reading does not fit a supported plate pattern, so no state or RTO can be decoded. Check the crop.
              </p>
            )}
            <p className="mt-3 flex items-center gap-1.5 text-[11px] text-command-muted">
              <Building2 className="w-3.5 h-3.5" />
              Public RTO directory (Wikipedia rev {origin?.source_revision ?? 'n/a'}, CC BY-SA 4.0). Says where a code is
              issued. The plate reading still needs review.
            </p>
          </div>
        </div>

      </div>
    </section>
  );
}
