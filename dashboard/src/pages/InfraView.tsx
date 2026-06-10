import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis } from 'recharts';
import { Building2, Shield, AlertTriangle, Activity } from 'lucide-react';

const structures = [
  { id: 'BRIDGE-KRPURAM-CAUVERY', name: 'KR Puram Cauvery Bridge', health: 87, vibration: 2.8, strain: 320, load: 0.62, crack: 0.08, status: 'Good', anomaly_pct: 2.0 },
  { id: 'BRIDGE-HEBBAL', name: 'Hebbal Flyover', health: 92, vibration: 3.2, strain: 280, load: 0.55, crack: 0.04, status: 'Excellent', anomaly_pct: 2.0 },
  { id: 'FLYOVER-EC', name: 'Electronic City Flyover', health: 78, vibration: 4.1, strain: 420, load: 0.71, crack: 0.15, status: 'Fair', anomaly_pct: 2.0 },
  { id: 'BRIDGE-TINFACTORY', name: 'Tin Factory Bridge', health: 85, vibration: 3.0, strain: 350, load: 0.58, crack: 0.10, status: 'Good', anomaly_pct: 2.0 },
  { id: 'BRIDGE-CHALLAGHATTA', name: 'Challaghatta Bridge', health: 90, vibration: 2.5, strain: 300, load: 0.52, crack: 0.06, status: 'Excellent', anomaly_pct: 2.0 },
];

const radarData = structures.map(s => ({
  structure: s.name.split(' ').slice(0, 2).join(' '),
  health: s.health,
  stability: Math.round(100 - (s.vibration / 5) * 100),
  load_margin: Math.round((1 - s.load) * 100),
  crack_safety: Math.round((1 - s.crack / 0.3) * 100),
  strain_safety: Math.round((1 - s.strain / 3400) * 100),
}));

const healthBars = structures.map(s => ({
  name: s.name.length > 16 ? s.name.slice(0, 16) + '…' : s.name,
  health: s.health,
  color: s.health >= 90 ? '#10b981' : s.health >= 80 ? '#3b82f6' : '#f59e0b',
}));

export default function InfraView() {
  return (
    <div style={{ padding: '1.5rem', maxWidth: 1400, margin: '0 auto' }}>
      <h2 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.5rem' }}>
        🏗️ Infrastructure Health — Bengaluru
      </h2>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', fontSize: '0.85rem' }}>
        5 structures • Isolation Forest anomaly detection • 98.0/100 accuracy
      </p>

      {/* KPI Row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem', marginBottom: '1.5rem' }}>
        <MiniKPI icon={<Building2 size={18} />} label="Structures" value="5" color="var(--accent-purple)" />
        <MiniKPI icon={<Shield size={18} />} label="All Healthy" value="✅" color="var(--accent-green)" />
        <MiniKPI icon={<AlertTriangle size={18} />} label="Anomaly Rate" value="2.0%" color="var(--accent-amber)" />
        <MiniKPI icon={<Activity size={18} />} label="F1 Score" value="49.3%" color="var(--accent-blue)" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', marginBottom: '1.5rem' }}>
        {/* Health Bars */}
        <div className="card animate-slide-in">
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>
            Health Score by Structure
          </h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={healthBars} layout="vertical" margin={{ left: 10 }}>
              <XAxis type="number" domain={[0, 100]} stroke="var(--text-secondary)" fontSize={10} />
              <YAxis type="category" dataKey="name" width={120} stroke="var(--text-secondary)" fontSize={10} />
              <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }} />
              <Bar dataKey="health" radius={[0, 4, 4, 0]}>
                {healthBars.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Radar Chart */}
        <div className="card animate-slide-in" style={{ animationDelay: '0.1s' }}>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>
            Multi-Axis Safety Radar — Hebbal Flyover
          </h3>
          <ResponsiveContainer width="100%" height={240}>
            <RadarChart data={[
              { axis: 'Health', val: 92 },
              { axis: 'Stability', val: 36 },
              { axis: 'Load Margin', val: 45 },
              { axis: 'Crack Safety', val: 87 },
              { axis: 'Strain Safety', val: 92 },
            ]}>
              <PolarGrid stroke="var(--border-color)" />
              <PolarAngleAxis dataKey="axis" stroke="var(--text-secondary)" fontSize={10} />
              <PolarRadiusAxis domain={[0, 100]} tick={false} />
              <Radar dataKey="val" stroke="#8b5cf6" fill="#8b5cf6" fillOpacity={0.25} />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Structure Table */}
      <div className="card animate-slide-in" style={{ animationDelay: '0.2s' }}>
        <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>Sensor Readings</h3>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-secondary)', textAlign: 'left' }}>
                <th style={{ padding: '8px 12px' }}>Structure</th>
                <th style={{ padding: '8px 12px' }}>Strain (μϵ)</th>
                <th style={{ padding: '8px 12px' }}>Vibration (Hz)</th>
                <th style={{ padding: '8px 12px' }}>Load %</th>
                <th style={{ padding: '8px 12px' }}>Crack (mm)</th>
                <th style={{ padding: '8px 12px' }}>Status</th>
              </tr>
            </thead>
            <tbody>
              {structures.map(s => (
                <tr key={s.id} style={{ borderBottom: '1px solid var(--border-color)' }}>
                  <td style={{ padding: '10px 12px', fontWeight: 500 }}>{s.name}</td>
                  <td style={{ padding: '10px 12px' }}>{s.strain}</td>
                  <td style={{ padding: '10px 12px' }}>{s.vibration}</td>
                  <td style={{ padding: '10px 12px' }}>{(s.load * 100).toFixed(0)}%</td>
                  <td style={{ padding: '10px 12px' }}>{s.crack}</td>
                  <td style={{ padding: '10px 12px' }}>
                    <span className={`badge badge-${s.status === 'Excellent' ? 'info' : s.status === 'Good' ? 'info' : 'warning'}`}>
                      {s.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function MiniKPI({ icon, label, value, color }: { icon: React.ReactNode; label: string; value: string; color: string }) {
  return (
    <div className="card" style={{ display: 'flex', alignItems: 'center', gap: '12px', padding: '1rem' }}>
      <div style={{ color }}>{icon}</div>
      <div>
        <div style={{ fontSize: '1.1rem', fontWeight: 700, color }}>{value}</div>
        <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>{label}</div>
      </div>
    </div>
  );
}
