import { ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Activity, Building2, Cloud, LayoutDashboard, Map } from 'lucide-react';

interface LayoutProps {
  children: ReactNode;
}

const navItems = [
  { path: '/', label: 'Twin Overview', icon: LayoutDashboard },
  { path: '/map', label: 'City Map', icon: Map },
  { path: '/traffic', label: 'Traffic', icon: Activity },
  { path: '/infra', label: 'Infrastructure', icon: Building2 },
  { path: '/env', label: 'Environment', icon: Cloud },
];

export default function Layout({ children }: LayoutProps) {
  const location = useLocation();

  return (
    <div style={{ display: 'flex', minHeight: '100vh' }}>
      {/* Sidebar */}
      <aside style={{
        width: '260px',
        background: 'var(--bg-secondary)',
        borderRight: '1px solid var(--border-color)',
        padding: '1.5rem 1rem',
        display: 'flex',
        flexDirection: 'column',
        gap: '0.5rem',
      }}>
        <div style={{ padding: '0 0.5rem 1.5rem', borderBottom: '1px solid var(--border-color)', marginBottom: '1rem' }}>
          <h1 style={{ fontSize: '1.25rem', fontWeight: 700, background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>
            Svatantra-Nagari
          </h1>
          <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
            Digital Twin • Bengaluru
          </p>
        </div>

        {navItems.map(({ path, label, icon: Icon }) => (
          <Link
            key={path}
            to={path}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '12px',
              padding: '10px 14px',
              borderRadius: '10px',
              textDecoration: 'none',
              color: location.pathname === path ? 'var(--accent-blue)' : 'var(--text-secondary)',
              background: location.pathname === path ? 'rgba(59,130,246,0.1)' : 'transparent',
              fontWeight: location.pathname === path ? 600 : 400,
              transition: 'all 0.2s ease',
            }}
          >
            <Icon size={18} />
            {label}
          </Link>
        ))}
      </aside>

      {/* Main content */}
      <main style={{ flex: 1, overflow: 'auto', background: 'var(--bg-primary)' }}>
        {children}
      </main>
    </div>
  );
}
