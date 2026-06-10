import { Activity, Building2, Cloud, AlertTriangle, Zap, TrendingUp, Shield, Wind } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis } from 'recharts';

const corridorData = [
  { name: 'Silk Board', density: 72, speed: 14, color: '#ef4444' },
  { name: 'ORR Marath.', density: 58, speed: 22, color: '#f59e0b' },
  { name: 'Hebbal', density: 45, speed: 28, color: '#f59e0b' },
  { name: 'Whitefield', density: 82, speed: 11, color: '#ef4444' },
  { name: 'KR Puram', density: 67, speed: 16, color: '#f59e0b' },
  { name: 'Bannerghatta', density: 78, speed: 12, color: '#ef4444' },
  { name: 'Hosur EC', density: 52, speed: 25, color: '#10b981' },
  { name: 'MG Road', density: 85, speed: 9, color: '#ef4444' },
];

const structureData = [
  { structure: 'KR Puram Bridge', health: 87, status: 'Good' },
  { structure: 'Hebbal Flyover', health: 92, status: 'Excellent' },
  { structure: 'EC Flyover', health: 78, status: 'Fair' },
  { structure: 'Tin Factory Br.', health: 85, status: 'Good' },
  { structure: 'Challaghatta Br.', health: 90, status: 'Excellent' },
];

const aqData = [
  { district: 'Peenya', pm25: 87.2, aqi: 168, status: 'Unhealthy' },
  { district: 'Bommana.', pm25: 57.8, aqi: 112, status: 'USG' },
  { district: 'Whitefield', pm25: 50.9, aqi: 98, status: 'Moderate' },
  { district: 'E-City', pm25: 54.7, aqi: 105, status: 'USG' },
];

const energyMix = [
  { name: 'Coal', value: 1300, color: '#ef4444' },
  { name: 'Solar', value: 1500, color: '#f59e0b' },
  { name: 'Wind', value: 500, color: '#3b82f6' },
  { name: 'Hydro', value: 500, color: '#10b981' },
];

const modelScores = [
  { model: 'Traffic LSTM', score: 92.0 },
  { model: 'Infra IF', score: 98.0 },
  { model: 'Env XGBoost', score: 92.1 },
  { model: 'LP Optimizer', score: 100 },
];

export default function TwinDashboard() {
  const totalDemand = 3800;
  const renewablePct = ((1500 + 500 + 500) / totalDemand * 100).toFixed(1);

  return (
    <div style={{ padding: '1.5rem', maxWidth: 1400, margin: '0 auto' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
        <div>
          <h2 style={{ fontSize: '1.75rem', fontWeight: 700 }}>Digital Twin Overview</h2>
          <p style={{ color: 'var(--text-secondary)', marginTop: '4px' }}>
            Bengaluru • 120-day model • Part 19 compliant
          </p>
        </div>
        <div style={{
          display: 'flex', alignItems: 'center', gap: '8px',
          padding: '6px 14px', borderRadius: '20px',
          background: 'rgba(16,185,129,0.1)',
          border: '1px solid rgba(16,185,129,0.3)',
          color: 'var(--accent-green)',
          fontSize: '0.8rem', fontWeight: 600,
        }}>
          <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--accent-green)' }} />
          Models Trained
        </div>
      </div>

      {/* KPI Cards */}
      <div className="kpi-grid" style={{ marginBottom: '1.5rem' }}>
        <KPICard icon={<Activity size={20} />} label="Corridors" value={8} sub="Monitored" color="var(--accent-blue)" />
        <KPICard icon={<Building2 size={20} />} label="Structures" value={5} sub="Healthy" color="var(--accent-purple)" />
        <KPICard icon={<Cloud size={20} />} label="AQ Zones" value={4} sub="Districts" color="var(--accent-green)" />
        <KPICard icon={<Zap size={20} />} label="Energy" value={`${renewablePct}%`} sub="Renewable" color="var(--accent-amber)" />
      </div>

      {/* Model Score Summary */}
      <div className="card animate-slide-in" style={{ marginBottom: '1.5rem' }}>
        <h3 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Shield size={16} color="var(--accent-green)" /> Model Performance — 120-Day Training
        </h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem' }}>
          {modelScores.map(m => (
            <div key={m.model} style={{ textAlign: 'center' }}>
              <div style={{
                fontSize: '1.75rem', fontWeight: 700,
                color: m.score >= 95 ? 'var(--accent-green)' : m.score >= 90 ? 'var(--accent-blue)' : 'var(--accent-amber)',
                marginBottom: 4,
              }}>
                {m.score}
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{m.model}</div>
              <div style={{
                height: 4, borderRadius: 2, marginTop: 8,
                background: 'var(--border-color)',
              }}>
                <div style={{
                  height: '100%', borderRadius: 2, width: `${m.score}%`,
                  background: m.score >= 95 ? 'var(--accent-green)' : m.score >= 90 ? 'var(--accent-blue)' : 'var(--accent-amber)',
                  transition: 'width 1s ease',
                }} />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', marginBottom: '1.5rem' }}>
        {/* Traffic Corridors Bar Chart */}
        <div className="card animate-slide-in">
          <h3 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Activity size={16} color="var(--accent-blue)" /> Traffic Density by Corridor
          </h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={corridorData} layout="vertical" margin={{ left: 10 }}>
              <XAxis type="number" domain={[0, 100]} stroke="var(--text-secondary)" fontSize={11} />
              <YAxis type="category" dataKey="name" stroke="var(--text-secondary)" fontSize={11} width={90} />
              <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8 }} />
              <Bar dataKey="density" radius={[0, 4, 4, 0]}>
                {corridorData.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Energy Mix Pie */}
        <div className="card animate-slide-in" style={{ animationDelay: '0.1s' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Zap size={16} color="var(--accent-amber)" /> BESCOM Energy Mix (LP Optimized)
          </h3>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <ResponsiveContainer width="55%" height={220}>
              <PieChart>
                <Pie data={energyMix} dataKey="value" cx="50%" cy="50%" innerRadius={55} outerRadius={85} paddingAngle={3}>
                  {energyMix.map((entry, i) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8 }} />
              </PieChart>
            </ResponsiveContainer>
            <div style={{ flex: 1, paddingLeft: '1rem' }}>
              {energyMix.map(e => (
                <div key={e.name} style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8, fontSize: '0.85rem' }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <div style={{ width: 10, height: 10, borderRadius: 2, background: e.color }} />
                    {e.name}
                  </span>
                  <span style={{ fontWeight: 600 }}>{e.value} MW</span>
                </div>
              ))}
              <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: 8, marginTop: 4 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', fontWeight: 600 }}>
                  <span>Total Demand</span>
                  <span>{totalDemand} MW</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem' }}>
        {/* Structure Health */}
        <div className="card animate-slide-in" style={{ animationDelay: '0.2s' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Building2 size={16} color="var(--accent-purple)" /> Structure Health
          </h3>
          {structureData.map(s => (
            <div key={s.structure} style={{
              display: 'flex', justifyContent: 'space-between', alignItems: 'center',
              padding: '10px 0', borderBottom: '1px solid var(--border-color)',
            }}>
              <span style={{ fontSize: '0.85rem' }}>{s.structure}</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div style={{ width: 80, height: 6, background: 'var(--border-color)', borderRadius: 3 }}>
                  <div style={{
                    height: '100%', width: `${s.health}%`, borderRadius: 3,
                    background: s.health >= 90 ? 'var(--accent-green)' : s.health >= 80 ? 'var(--accent-blue)' : 'var(--accent-amber)',
                  }} />
                </div>
                <span style={{
                  fontSize: '0.8rem', fontWeight: 600, width: 36, textAlign: 'right',
                  color: s.health >= 90 ? 'var(--accent-green)' : s.health >= 80 ? 'var(--accent-blue)' : 'var(--accent-amber)',
                }}>{s.health}%</span>
              </div>
            </div>
          ))}
        </div>

        {/* Air Quality */}
        <div className="card animate-slide-in" style={{ animationDelay: '0.3s' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Wind size={16} color="var(--accent-green)" /> Air Quality Index
          </h3>
          {aqData.map(a => (
            <div key={a.district} style={{
              display: 'flex', justifyContent: 'space-between', alignItems: 'center',
              padding: '10px 0', borderBottom: '1px solid var(--border-color)',
            }}>
              <div>
                <div style={{ fontSize: '0.85rem', fontWeight: 500 }}>{a.district}</div>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>PM2.5: {a.pm25} μg/m³</div>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span style={{
                  fontSize: '1.1rem', fontWeight: 700,
                  color: a.aqi > 150 ? 'var(--accent-red)' : a.aqi > 100 ? 'var(--accent-amber)' : 'var(--accent-green)',
                }}>{a.aqi}</span>
                <span className={`badge badge-${a.aqi > 150 ? 'critical' : a.aqi > 100 ? 'warning' : 'info'}`}>
                  {a.status}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function KPICard({ icon, label, value, sub, color }: { icon: React.ReactNode; label: string; value: string | number; sub: string; color: string }) {
  return (
    <div className="card" style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
      <div style={{ width: 44, height: 44, borderRadius: 12, display: 'flex', alignItems: 'center', justifyContent: 'center', background: `${color}15`, color }}>
        {icon}
      </div>
      <div>
        <p style={{ fontSize: '1.5rem', fontWeight: 700, color }}>{value}</p>
        <p style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>{label} • {sub}</p>
      </div>
    </div>
  );
}
