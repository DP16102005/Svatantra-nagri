import { Routes, Route } from 'react-router-dom';
import TwinDashboard from './pages/TwinDashboard';
import TrafficView from './pages/TrafficView';
import InfraView from './pages/InfraView';
import EnvView from './pages/EnvView';
import CityMap3D from './components/CityMap3D';
import Layout from './components/Layout';

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<TwinDashboard />} />
        <Route path="/map" element={<CityMap3D />} />
        <Route path="/traffic" element={<TrafficView />} />
        <Route path="/infra" element={<InfraView />} />
        <Route path="/env" element={<EnvView />} />
      </Routes>
    </Layout>
  );
}
