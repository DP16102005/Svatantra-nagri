import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, PieChart, Pie, AreaChart, Area } from 'recharts';
import { Cloud, Wind, Zap, AlertTriangle, Thermometer } from 'lucide-react';

const districts = [
  { name: 'Peenya', pm25: 87.2, mae: 5.20, recall: 98.6, accuracy: 94.0, industrial: true, aqi: 168 },
  { name: 'Bommanahalli', pm25: 57.8, mae: 4.64, recall: 83.5, accuracy: 92.0, industrial: false, aqi: 112 },
  { name: 'Whitefield', pm25: 50.9, mae: 4.64, recall: 91.5, accuracy: 90.8, industrial: false, aqi: 98 },
  { name: 'E-City', pm25: 54.7, mae: 4.59, recall: 83.3, accuracy: 91.6, industrial: false, aqi: 105 },
];

const energyMix = [
  { name: 'Coal', value: 1300, color: '#ef4444' },
  { name: 'Solar', value: 1500, color: '#f59e0b' },
  { name: 'Wind', value: 500, color: '#3b82f6' },
  { name: 'Hydro', value: 500, color: '#10b981' },
];

// Simulated 24hr PM2.5 profile for Peenya
const pm25Hourly = Array.from({ length: 24 }, (_, h) => {
  const isRush = (h >= 7 && h <= 10) || (h >= 17 && h <= 20);
  const isNight = h >= 23 || h <= 4;
  let pm25 = 72;
  if (isRush) pm25 = 95 + Math.random() * 25;
  else if (isNight) pm25 = 55 + Math.random() * 10;
  else pm25 = 70 + Math.random() * 15;
  return { hour: `${h}:00`, pm25: Math.round(pm25), threshold: 60 };
});

const aqiComparison = districts.map(d => ({
  name: d.name,
  aqi: d.aqi,
  color: d.aqi > 150 ? '#ef4444' : d.aqi > 100 ? '#f59e0b' : '#10b981',
}));

export default function EnvView() {
  return (
    <div style={{ padding: '1.5rem', maxWidth: 1400, margin: '0 auto' }}>
      <h2 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.5rem' }}>
        🌿 Environment & Energy — Bengaluru
      </h2>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', fontSize: '0.85rem' }}>
        4 AQ zones • XGBoost PM2.5 predictor • 92.1/100 accuracy • CPCB AQI formula
      </p>

      {/* KPI Row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem', marginBottom: '1.5rem' }}>
        <MiniKPI icon={<Cloud size={18} />} label="AQ Zones" value="4" color="var(--accent-green)" />
        <MiniKPI icon={<AlertTriangle size={18} />} label="Highest AQI" value="168" color="var(--accent-red)" />
        <MiniKPI icon={<Zap size={18} />} label="LP Feasible" value="8/8" color="var(--accent-amber)" />
        <MiniKPI icon={<Wind size={18} />} label="Renewable" value="65.8%" color="var(--accent-blue)" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', marginBottom: '1.5rem' }}>
        {/* Peenya 24hr PM2.5 */}
        <div className="card animate-slide-in">
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>
            Peenya Industrial — 24hr PM2.5 Profile
          </h3>
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={pm25Hourly}>
              <defs>
                <linearGradient id="pm25Grad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="hour" stroke="var(--text-secondary)" fontSize={10} interval={3} />
              <YAxis stroke="var(--text-secondary)" fontSize={10} />
              <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }} />
              <Area type="monotone" dataKey="threshold" stroke="#f59e0b" strokeDasharray="5 5" fill="none" name="CPCB Threshold" />
              <Area type="monotone" dataKey="pm25" stroke="#ef4444" fill="url(#pm25Grad)" strokeWidth={2} name="PM2.5 (μg/m³)" />
            </AreaChart>
          </ResponsiveContainer>
          <p style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', marginTop: 8, textAlign: 'center' }}>
            Dashed line = CPCB 60 μg/m³ breach threshold
          </p>
        </div>

        {/* AQI Comparison */}
        <div className="card animate-slide-in" style={{ animationDelay: '0.1s' }}>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>
            AQI by District (Indian CPCB)
          </h3>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={aqiComparison}>
              <XAxis dataKey="name" stroke="var(--text-secondary)" fontSize={11} />
              <YAxis stroke="var(--text-secondary)" fontSize={10} />
              <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }} />
              <Bar dataKey="aqi" radius={[4, 4, 0, 0]}>
                {aqiComparison.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem' }}>
        {/* XGBoost Performance Table */}
        <div className="card animate-slide-in" style={{ animationDelay: '0.2s' }}>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>
            XGBoost PM2.5 — Model Performance
          </h3>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-secondary)', textAlign: 'left' }}>
                <th style={{ padding: '8px 12px' }}>District</th>
                <th style={{ padding: '8px 12px' }}>Mean PM2.5</th>
                <th style={{ padding: '8px 12px' }}>MAE</th>
                <th style={{ padding: '8px 12px' }}>Recall</th>
                <th style={{ padding: '8px 12px' }}>Accuracy</th>
              </tr>
            </thead>
            <tbody>
              {districts.map(d => (
                <tr key={d.name} style={{ borderBottom: '1px solid var(--border-color)' }}>
                  <td style={{ padding: '10px 12px', fontWeight: 500 }}>
                    {d.name} {d.industrial && <span style={{ fontSize: '0.7rem', color: 'var(--accent-red)' }}>🏭</span>}
                  </td>
                  <td style={{ padding: '10px 12px' }}>{d.pm25} μg/m³</td>
                  <td style={{ padding: '10px 12px', color: 'var(--accent-amber)' }}>{d.mae}</td>
                  <td style={{ padding: '10px 12px', color: d.recall >= 85 ? 'var(--accent-green)' : 'var(--accent-amber)', fontWeight: 600 }}>
                    {d.recall}%
                  </td>
                  <td style={{ padding: '10px 12px' }}>
                    <span style={{ fontWeight: 700, color: 'var(--accent-green)' }}>{d.accuracy}</span>/100
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Energy Mix */}
        <div className="card animate-slide-in" style={{ animationDelay: '0.3s' }}>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '1rem' }}>
            ⚡ BESCOM Energy Mix (LP Optimized)
          </h3>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <ResponsiveContainer width="50%" height={200}>
              <PieChart>
                <Pie data={energyMix} dataKey="value" cx="50%" cy="50%" innerRadius={50} outerRadius={80} paddingAngle={3}>
                  {energyMix.map((entry, i) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8 }} />
              </PieChart>
            </ResponsiveContainer>
            <div style={{ flex: 1, paddingLeft: '0.5rem' }}>
              {energyMix.map(e => (
                <div key={e.name} style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 10, fontSize: '0.85rem' }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <div style={{ width: 10, height: 10, borderRadius: 2, background: e.color }} />
                    {e.name}
                  </span>
                  <span style={{ fontWeight: 600 }}>{e.value} MW</span>
                </div>
              ))}
              <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: 8, display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', fontWeight: 700 }}>
                <span>Demand</span><span>3,800 MW</span>
              </div>
            </div>
          </div>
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
