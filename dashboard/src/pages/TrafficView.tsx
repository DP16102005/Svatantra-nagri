import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, AreaChart, Area } from 'recharts';
import { Activity, TrendingDown, Clock, AlertTriangle } from 'lucide-react';

const corridors = [
  { id: 'silk_board', name: 'Silk Board Junction', baseline: 35, peak: 12, lanes: 6, len: 2.4 },
  { id: 'orr_marathahalli', name: 'ORR Marathahalli', baseline: 40, peak: 15, lanes: 6, len: 3.1 },
  { id: 'hebbal', name: 'Hebbal Flyover', baseline: 45, peak: 18, lanes: 8, len: 2.8 },
  { id: 'whitefield_itpl', name: 'Whitefield ITPL', baseline: 30, peak: 10, lanes: 4, len: 3.5 },
  { id: 'kr_puram', name: 'KR Puram Bridge', baseline: 32, peak: 11, lanes: 4, len: 2.0 },
  { id: 'bannerghatta', name: 'Bannerghatta Road', baseline: 28, peak: 9, lanes: 4, len: 4.2 },
  { id: 'hosur_ecity', name: 'Hosur Road – E-City', baseline: 38, peak: 14, lanes: 6, len: 5.0 },
  { id: 'mg_road', name: 'MG Road', baseline: 25, peak: 8, lanes: 4, len: 1.8 },
];

// Simulated 24hr speed profile for Silk Board
const hourlyProfile = Array.from({ length: 24 }, (_, h) => {
  const isPeakAM = h >= 7 && h <= 10;
  const isPeakPM = h >= 17 && h <= 20;
  const isNight = h >= 22 || h <= 5;
  let speed = 35;
  if (isPeakAM || isPeakPM) speed = 12 + Math.random() * 5;
  else if (isNight) speed = 45 + Math.random() * 10;
  else speed = 28 + Math.random() * 8;
  return { hour: `${h}:00`, speed: Math.round(speed), density: Math.round(100 - speed * 1.2) };
});

const speedComparison = corridors.map(c => ({
  name: c.name.length > 14 ? c.name.slice(0, 14) + '…' : c.name,
  baseline: c.baseline,
  peak: c.peak,
  congestionDrop: Math.round((1 - c.peak / c.baseline) * 100),
}));

export default function TrafficView() {
  return (
    <div style={{ padding: '1.5rem', maxWidth: 1400, margin: '0 auto' }}>
      <h2 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.5rem' }}>
        🚦 Traffic Corridors — Bengaluru
      </h2>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', fontSize: '0.85rem' }}>
        8 corridors • LSTM+Attention 14-feature forecaster • 92.0/100 accuracy
      </p>

      {/* KPI Row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem', marginBottom: '1.5rem' }}>
        <MiniKPI icon={<Activity size={18} />} label="Corridors" value="8" color="var(--accent-blue)" />
        <MiniKPI icon={<TrendingDown size={18} />} label="Worst Speed" value="8 km/h" color="var(--accent-red)" />
        <MiniKPI icon={<Clock size={18} />} label="Peak Hours" value="7:30–10 AM" color="var(--accent-amber)" />
        <MiniKPI icon={<AlertTriangle size={18} />} label="Val MAE" value="8.0%" color="var(--accent-green)" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', marginBottom: '1.5rem' }}>
        {/* 24hr Speed Profile */}
        <div className="card animate-slide-in">
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>
            Silk Board — 24hr Speed Profile
          </h3>
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={hourlyProfile}>
              <defs>
                <linearGradient id="speedGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="hour" stroke="var(--text-secondary)" fontSize={10} interval={3} />
              <YAxis stroke="var(--text-secondary)" fontSize={10} unit=" km/h" />
              <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }} />
              <Area type="monotone" dataKey="speed" stroke="#3b82f6" fill="url(#speedGrad)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* Baseline vs Peak Speed */}
        <div className="card animate-slide-in" style={{ animationDelay: '0.1s' }}>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>
            Baseline vs Peak Speed (km/h)
          </h3>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={speedComparison} layout="vertical" margin={{ left: 10 }}>
              <XAxis type="number" stroke="var(--text-secondary)" fontSize={10} />
              <YAxis type="category" dataKey="name" width={100} stroke="var(--text-secondary)" fontSize={10} />
              <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }} />
              <Bar dataKey="baseline" fill="#3b82f6" radius={[0, 2, 2, 0]} name="Baseline" />
              <Bar dataKey="peak" fill="#ef4444" radius={[0, 2, 2, 0]} name="Peak" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Corridor Table */}
      <div className="card animate-slide-in" style={{ animationDelay: '0.2s' }}>
        <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>All Corridors</h3>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-secondary)', textAlign: 'left' }}>
                <th style={{ padding: '8px 12px' }}>Corridor</th>
                <th style={{ padding: '8px 12px' }}>Length</th>
                <th style={{ padding: '8px 12px' }}>Lanes</th>
                <th style={{ padding: '8px 12px' }}>Baseline</th>
                <th style={{ padding: '8px 12px' }}>Peak</th>
                <th style={{ padding: '8px 12px' }}>Drop</th>
              </tr>
            </thead>
            <tbody>
              {corridors.map(c => {
                const drop = Math.round((1 - c.peak / c.baseline) * 100);
                return (
                  <tr key={c.id} style={{ borderBottom: '1px solid var(--border-color)' }}>
                    <td style={{ padding: '10px 12px', fontWeight: 500 }}>{c.name}</td>
                    <td style={{ padding: '10px 12px' }}>{c.len} km</td>
                    <td style={{ padding: '10px 12px' }}>{c.lanes}</td>
                    <td style={{ padding: '10px 12px' }}>{c.baseline} km/h</td>
                    <td style={{ padding: '10px 12px', color: 'var(--accent-red)', fontWeight: 600 }}>{c.peak} km/h</td>
                    <td style={{ padding: '10px 12px' }}>
                      <span style={{
                        color: drop > 65 ? 'var(--accent-red)' : drop > 55 ? 'var(--accent-amber)' : 'var(--accent-green)',
                        fontWeight: 600,
                      }}>-{drop}%</span>
                    </td>
                  </tr>
                );
              })}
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
