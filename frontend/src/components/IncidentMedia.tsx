// @ts-nocheck
// Recording of one incident. Images and video are fetched with the login header and shown from
// local blob URLs, because <img> and <video> tags cannot send a Basic login by themselves.
import { useEffect, useState } from 'react';
import { authHeader } from '../auth';

const API = import.meta.env.VITE_API_BASE ?? '/api';

const blobUrl = async (path) => {
  const r = await fetch(`${API}/${path}`, { headers: authHeader() });
  if (!r.ok) throw new Error(String(r.status));
  return URL.createObjectURL(await r.blob());
};

export default function IncidentMedia({ accidentId }) {
  const [media, setMedia] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    const urls = [];
    setMedia(null);
    setFailed(false);
    (async () => {
      try {
        const r = await fetch(`${API}/accidents/${accidentId}/media`, { headers: authHeader() });
        if (!r.ok) throw new Error(String(r.status));
        const m = await r.json();
        const [clip, frame] = await Promise.all([
          m.clip ? blobUrl(m.clip).catch(() => null) : null,
          m.frame ? blobUrl(m.frame).catch(() => null) : null,
        ]);
        [clip, frame].forEach((u) => u && urls.push(u));
        if (live) setMedia({ clip, frame });
      } catch {
        if (live) setFailed(true);
      }
    })();
    return () => {
      live = false;
      urls.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [accidentId]);

  const box = { border: '1px solid #30363d', borderRadius: 8, background: '#0d1117', overflow: 'hidden' };
  const note = { padding: 16, color: '#8b949e', fontSize: 13 };

  return (
    <div style={box}>
      <div style={{ padding: '8px 12px', color: '#e6edf3', fontSize: 13, fontWeight: 600 }}>Camera recording</div>
      {failed && <div style={note}>Could not load the recording.</div>}
      {!failed && !media && <div style={note}>Loading…</div>}
      {media?.clip && (
        <video key={media.clip} src={media.clip} poster={media.frame || undefined} controls autoPlay muted loop playsInline style={{ width: '100%', display: 'block', background: '#000' }} />
      )}
      {media && !media.clip && media.frame && <img src={media.frame} alt="Detection frame" style={{ width: '100%', display: 'block' }} />}
      {media && !media.clip && !media.frame && <div style={note}>No recording for this incident.</div>}
      <div style={{ padding: '6px 12px', color: '#8b949e', fontSize: 11 }}>Automated detection from a prototype. Verify before acting.</div>
    </div>
  );
}
