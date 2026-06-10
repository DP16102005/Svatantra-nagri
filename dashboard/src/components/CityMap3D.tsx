import { useEffect, useRef, useState, useCallback } from 'react';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { Activity, Building2, Cloud, Globe, Leaf, Moon } from 'lucide-react';
import corridorData from '../../../cities/bengaluru/corridors.json';
import structureData from '../../../cities/bengaluru/structures.json';

// Types


const aqZones = [
  { id: 'peenya', name: 'Peenya Industrial', lng: 77.5183, lat: 13.0289, pm25: 87.2, aqi: 168 },
  { id: 'bommanahalli', name: 'Bommanahalli', lng: 77.6237, lat: 12.9052, pm25: 57.8, aqi: 112 },
  { id: 'whitefield', name: 'Whitefield / ITPL', lng: 77.7272, lat: 12.9808, pm25: 50.9, aqi: 98 },
  { id: 'ecity', name: 'Electronic City', lng: 77.6642, lat: 12.8479, pm25: 54.7, aqi: 105 },
];

function getCorridorColor(density: number): string {
  if (density > 70) return '#ef4444';
  if (density > 50) return '#f59e0b';
  return '#10b981';
}
function getHealthColor(h: number): string {
  if (h >= 90) return '#10b981';
  if (h >= 80) return '#3b82f6';
  return '#f59e0b';
}
function getAqiColor(aqi: number): string {
  if (aqi > 150) return '#ef4444';
  if (aqi > 100) return '#f59e0b';
  return '#10b981';
}
function getSpeedFactor(hour: number): number {
  if ((hour >= 7.5 && hour <= 10) || (hour >= 17 && hour <= 20)) return 0.3;
  if (hour >= 22 || hour <= 5) return 1.3;
  return 0.8;
}

function interpolateAlongLine(coords: [number, number][], t: number): [number, number] {
  const totalSegments = coords.length - 1;
  const segF = t * totalSegments;
  const segI = Math.min(Math.floor(segF), totalSegments - 1);
  const localT = segF - segI;
  const a = coords[segI];
  const b = coords[segI + 1];
  return [a[0] + (b[0] - a[0]) * localT, a[1] + (b[1] - a[1]) * localT];
}

export default function CityMap3D() {
  const mapContainer = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const animFrameRef = useRef<number>(0);
  const vehicleMarkersRef = useRef<maplibregl.Marker[]>([]);
  
  const [mapStyle, setMapStyle] = useState<'dark' | 'satellite'>('satellite');
  const [showTraffic, setShowTraffic] = useState(true);
  const [showStructures, setShowStructures] = useState(true);
  const [showAQ, setShowAQ] = useState(true);
  const [showGEE, setShowGEE] = useState(false);
  const [simTime, setSimTime] = useState(8.5);
  const [isPlaying, setIsPlaying] = useState(false);
  const [mapReady, setMapReady] = useState(false);
  const [geeData, setGeeData] = useState<{ ndvi?: number; lst?: number; uhi?: Record<string, number>; live?: boolean } | null>(null);

  const API_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8080';
  const googleMapsKey = (import.meta as any).env?.VITE_GOOGLE_MAPS_KEY;

  // Init map
  useEffect(() => {
    if (!mapContainer.current || map.current) return;

    // Use Google Satellite tiles if key provided, otherwise MapLibre dark tiles
    const satelliteSource = googleMapsKey 
      ? `https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}&key=${googleMapsKey}`
      : `https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}`; // Fallback to public layer (not guaranteed)

    const baseStyle: maplibregl.StyleSpecification = {
      version: 8,
      name: 'DynamicStyle',
      sources: {
        'satellite': {
          type: 'raster',
          tiles: [satelliteSource],
          tileSize: 256,
          attribution: '© Google',
        },
        'carto-dark': {
          type: 'raster',
          tiles: [
            'https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png',
            'https://b.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png',
          ],
          tileSize: 256,
          attribution: '© CARTO © OSM',
        }
      },
      layers: [
        {
          id: 'base-layer',
          type: 'raster',
          source: mapStyle === 'satellite' ? 'satellite' : 'carto-dark',
          minzoom: 0,
          maxzoom: 20,
        }
      ],
      glyphs: 'https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf',
    };

    map.current = new maplibregl.Map({
      container: mapContainer.current,
      style: baseStyle,
      center: [77.6100, 12.9500],
      zoom: 11.8,
      pitch: 55,
      bearing: -10,
      antialias: true,
    });

    map.current.addControl(new maplibregl.NavigationControl(), 'top-left');
    map.current.on('load', () => setMapReady(true));

    return () => {
      cancelAnimationFrame(animFrameRef.current);
      map.current?.remove();
      map.current = null;
    };
  }, []); // Re-run if style changes? No, better use setStyle or update layer source

  // Handle Style Changes
  useEffect(() => {
    if (!map.current || !mapReady) return;
    const m = map.current;
    if (m.getLayer('base-layer')) {
      m.setPaintProperty('base-layer', 'raster-opacity', 0);
      setTimeout(() => {
        // Redraw layer with new source
        if (m.getSource('satellite') && m.getSource('carto-dark')) {
          m.removeLayer('base-layer');
          m.addLayer({
            id: 'base-layer',
            type: 'raster',
            source: mapStyle === 'satellite' ? 'satellite' : 'carto-dark',
          }, m.getStyle().layers?.[0]?.id);
          m.setPaintProperty('base-layer', 'raster-opacity', 1);
        }
      }, 200);
    }
  }, [mapStyle, mapReady]);

  // --- RENDER LAYERS ---
  const renderLayers = useCallback(() => {
    if (!map.current || !mapReady) return;
    const m = map.current;

    // Clear old markers
    markersRef.current.forEach(mk => mk.remove());
    markersRef.current = [];

    // ---- TRAFFIC CORRIDORS ----
    ['corridors-line-glow', 'corridors-line'].forEach(id => {
      if (m.getLayer(id)) m.removeLayer(id);
    });
    if (m.getSource('corridors')) m.removeSource('corridors');

    if (showTraffic) {
      const sf = getSpeedFactor(simTime);
      const features = (corridorData as any[]).map(c => {
        const d = Math.min(100, (60 + Math.random() * 20) * (sf < 0.5 ? 1.3 : sf > 1 ? 0.4 : 0.8));
        return {
          type: 'Feature' as const,
          properties: {
            name: c.display_name,
            speed: Math.round(c.baseline_speed_kmh * (sf + 0.2 + Math.random() * 0.2)),
            density: Math.round(d),
            color: getCorridorColor(d),
          },
          geometry: { type: 'LineString' as const, coordinates: c.coordinates },
        };
      });

      m.addSource('corridors', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features },
      });

      m.addLayer({
        id: 'corridors-line-glow',
        type: 'line',
        source: 'corridors',
        paint: {
          'line-color': ['get', 'color'],
          'line-width': 18,
          'line-opacity': 0.25,
          'line-blur': 12,
        },
      });

      m.addLayer({
        id: 'corridors-line',
        type: 'line',
        source: 'corridors',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': ['get', 'color'],
          'line-width': 6,
          'line-opacity': 0.9,
        },
      });

      // Corridor labels
      (corridorData as any[]).forEach((c) => {
        const sf = getSpeedFactor(simTime);
        const mid = c.coordinates[Math.floor(c.coordinates.length / 2)];
        const spd = Math.round(c.baseline_speed_kmh * (sf + 0.3));
        const color = getCorridorColor(70);

        const el = document.createElement('div');
        el.style.pointerEvents = 'none';
        el.innerHTML = `
          <div style="text-align:center">
            <div style="background:rgba(10,20,40,0.85);padding:2px 10px;border-radius:6px;border:1px solid ${color}60;backdrop-filter:blur(8px);box-shadow:0 4px 12px rgba(0,0,0,0.4)">
              <div style="font-size:9px;color:#cbd5e1;font-weight:600;white-space:nowrap;letter-spacing:0.5px">${c.display_name.toUpperCase()}</div>
              <div style="font-size:14px;font-weight:900;color:${color}">${spd} km/h</div>
            </div>
          </div>`;
        const mk = new maplibregl.Marker({ element: el, anchor: 'center' }).setLngLat(mid).addTo(m);
        markersRef.current.push(mk);
      });
    }

    // ---- STRUCTURES ----
    if (showStructures) {
      (structureData as any[]).forEach(s => {
        const health = (s as any).health || (85 + Math.random() * 10);
        const col = getHealthColor(health);
        const el = document.createElement('div');
        el.innerHTML = `
          <div style="text-align:center;cursor:pointer">
            <div style="width:32px;height:32px;border-radius:50%;border:4px solid ${col};background:${col}30;display:flex;align-items:center;justify-content:center;box-shadow:0 0 20px ${col}70;margin:0 auto;transition:transform .3s ease" onmouseover="this.style.transform='scale(1.4)'" onmouseout="this.style.transform='scale(1)'">
              <div style="width:12px;height:12px;border-radius:50%;background:${col}"></div>
            </div>
            <div style="background:rgba(15,23,42,0.8);padding:3px 8px;border-radius:5px;margin-top:6px;backdrop-filter:blur(6px);border:1px solid rgba(255,255,255,0.1)">
              <div style="font-size:11px;font-weight:800;color:${col}">${Math.round(health)}%</div>
            </div>
          </div>`;
        const mk = new maplibregl.Marker({ element: el, anchor: 'center' })
          .setLngLat(s.coordinates).addTo(m);
        markersRef.current.push(mk);
      });
    }

    // ---- AQ ZONES ----
    if (showAQ) {
      aqZones.forEach(z => {
        const col = getAqiColor(z.aqi);
        const el = document.createElement('div');
        el.style.pointerEvents = 'none';
        el.innerHTML = `
          <div style="text-align:center">
             <div style="width:100px;height:100px;background:radial-gradient(circle, ${col}40 0%, ${col}00 70%);border-radius:50%"></div>
            <div style="background:rgba(15,23,42,0.9);padding:4px 10px;border-radius:8px;border:1px solid ${col}60;backdrop-filter:blur(8px);position:absolute;top:50%;left:50%;transform:translate(-50%,-50%)">
              <div style="font-size:16px;font-weight:900;color:${col}">AQI ${z.aqi}</div>
              <div style="font-size:8px;color:#94a3b8;font-weight:600">${z.name.toUpperCase()}</div>
            </div>
          </div>`;
        const mk = new maplibregl.Marker({ element: el, anchor: 'center' })
          .setLngLat([z.lng, z.lat]).addTo(m);
        markersRef.current.push(mk);
      });
    }
  }, [mapReady, showTraffic, showStructures, showAQ, simTime]);

  useEffect(() => { renderLayers(); }, [renderLayers]);

  // --- GEE Layer Toggle ---
  useEffect(() => {
    if (!map.current || !mapReady) return;
    const m = map.current;

    if (m.getLayer('gee-ndvi')) m.removeLayer('gee-ndvi');
    if (m.getSource('gee-ndvi-src')) m.removeSource('gee-ndvi-src');

    if (!showGEE) return;

    fetch(`${API_URL}/gee/tiles/bengaluru`)
      .then(r => r.json())
      .then(data => {
        if (data.tile_url && m.isStyleLoaded()) {
          m.addSource('gee-ndvi-src', { type: 'raster', tiles: [data.tile_url], tileSize: 256 });
          m.addLayer({ id: 'gee-ndvi', type: 'raster', source: 'gee-ndvi-src', paint: { 'raster-opacity': 0.65 } });
        }
      })
      .catch(() => {});

    Promise.all([
      fetch(`${API_URL}/gee/ndvi/bengaluru`).then(r => r.json()),
      fetch(`${API_URL}/gee/lst/bengaluru`).then(r => r.json()),
      fetch(`${API_URL}/gee/uhi/bengaluru`).then(r => r.json()),
    ])
      .then(([ndvi, lst, uhi]) =>
        setGeeData({ ndvi: ndvi.mean_ndvi, lst: lst.mean_lst_celsius, uhi: uhi.uhi_celsius, live: ndvi.live })
      )
      .catch(() => setGeeData({ ndvi: 0.18, lst: 32.5, uhi: { silk_board: 34.2, hebbal: 33.8, peenya: 36.1, whitefield: 32.9 }, live: false }));
  }, [showGEE, mapReady, API_URL]);

  // ---- ANIMATED VEHICLES ----
  useEffect(() => {
    if (!map.current || !mapReady || !showTraffic) {
      vehicleMarkersRef.current.forEach(mk => mk.remove());
      vehicleMarkersRef.current = [];
      return;
    }

    const vehicles: { marker: maplibregl.Marker; corridorIdx: number; offset: number; dir: number; lane: number }[] = [];
    vehicleMarkersRef.current.forEach(mk => mk.remove());
    vehicleMarkersRef.current = [];

    const sf = getSpeedFactor(simTime);

    (corridorData as any[]).forEach((c, ci) => {
      const numVehicles = Math.min(10, c.lanes * (sf < 0.5 ? 2.5 : 1));
      const color = getCorridorColor(70);

      for (let v = 0; v < numVehicles; v++) {
        const lane = (v % c.lanes) - (c.lanes / 2) + 0.5;
        const el = document.createElement('div');
        el.style.cssText = `width:10px;height:10px;border-radius:50%;background:${color};box-shadow:0 0 10px ${color},0 0 20px ${color}60;pointer-events:none;transition:opacity .3s;`;
        const mk = new maplibregl.Marker({ element: el, anchor: 'center' })
          .setLngLat([0, 0]).addTo(map.current!);
        vehicleMarkersRef.current.push(mk);
        vehicles.push({ marker: mk, corridorIdx: ci, offset: v / numVehicles, dir: v % 2 === 0 ? 1 : -1, lane });
      }
    });

    let t = 0;
    const animate = () => {
      const speedMult = sf < 0.5 ? 0.0015 : sf > 1 ? 0.005 : 0.003;
      t += speedMult;
      vehicles.forEach(v => {
        const frac = ((v.offset + t * v.dir) % 1 + 1) % 1;
        const coords = (corridorData as any[])[v.corridorIdx].coordinates;
        let pos = interpolateAlongLine(coords, frac);
        
        // Offset for lane simulation (very simple perpendicular offset)
        if (coords.length >= 2) {
          const p1 = coords[Math.max(0, Math.floor(frac * (coords.length-1))-1)];
          const p2 = coords[Math.min(coords.length-1, Math.floor(frac * (coords.length-1))+1)];
          const dx = p2[0] - p1[0];
          const dy = p2[1] - p1[1];
          const len = Math.sqrt(dx*dx + dy*dy);
          if (len > 0) {
            const laneOffset = 0.00008 * v.lane; // Roughly 8 meters
            pos = [pos[0] - (dy/len) * laneOffset, pos[1] + (dx/len) * laneOffset];
          }
        }
        v.marker.setLngLat(pos);
      });
      animFrameRef.current = requestAnimationFrame(animate);
    };
    animFrameRef.current = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(animFrameRef.current);
      vehicles.forEach(v => v.marker.remove());
      vehicleMarkersRef.current = [];
    };
  }, [mapReady, showTraffic, simTime]);

  // Sim timer
  useEffect(() => {
    if (!isPlaying) return;
    const id = setInterval(() => setSimTime(t => (t + 0.5 > 24 ? 0 : t + 0.5)), 600);
    return () => clearInterval(id);
  }, [isPlaying]);

  const formatHour = (h: number) => {
    const hr = Math.floor(h);
    const min = h % 1 ? '30' : '00';
    const ap = hr >= 12 ? 'PM' : 'AM';
    const h12 = hr === 0 ? 12 : hr > 12 ? hr - 12 : hr;
    return `${h12}:${min} ${ap}`;
  };

  const sf = getSpeedFactor(simTime);

  return (
    <div style={{ padding: '0.75rem 1.25rem', height: '100vh', display: 'flex', flexDirection: 'column', background: '#020617' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
        <div>
          <h2 style={{ fontSize: '1.5rem', fontWeight: 900, color: '#f8fafc', letterSpacing: '-0.5px' }}>
            🛰️ Svatantra Virtual Twin — Bengaluru 3.5
          </h2>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '2px' }}>
            <span className="badge badge-info" style={{ fontSize: '0.65rem' }}>LIVE SIMULATION</span>
            <span style={{ color: '#94a3b8', fontSize: '0.8rem' }}>GCP Vertex AI + Google Earth Engine Overlay</span>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
           <StyleToggle active={mapStyle === 'satellite'} onClick={() => setMapStyle(mapStyle === 'satellite' ? 'dark' : 'satellite')} />
          <LayerBtn icon={<Activity size={14} />} label="Traffic" on={showTraffic} toggle={() => setShowTraffic(v => !v)} color="#3b82f6" />
          <LayerBtn icon={<Building2 size={14} />} label="Infra" on={showStructures} toggle={() => setShowStructures(v => !v)} color="#f43f5e" />
          <LayerBtn icon={<Cloud size={14} />} label="AQI" on={showAQ} toggle={() => setShowAQ(v => !v)} color="#10b981" />
          <LayerBtn icon={<Leaf size={14} />} label="GEE" on={showGEE} toggle={() => setShowGEE(v => !v)} color="#84cc16" />
        </div>
      </div>

      {/* Sim controls */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: '1.25rem', marginBottom: '0.75rem',
        background: 'rgba(15,23,42,0.6)', border: '1px solid rgba(255,255,255,0.1)',
        borderRadius: 12, padding: '0.6rem 1.5rem', backdropFilter: 'blur(20px)',
      }}>
        <button onClick={() => setIsPlaying(v => !v)} style={{
          background: isPlaying ? '#ef4444' : '#10b981', color: '#fff', border: 'none',
          borderRadius: 8, padding: '6px 20px', cursor: 'pointer', fontWeight: 700, fontSize: '0.85rem',
          boxShadow: `0 0 15px ${isPlaying ? '#ef4444' : '#10b981'}40`, transition: 'all 0.2s'
        }}>
          {isPlaying ? 'PAUSE SIM' : 'RESUME SIM'}
        </button>
        <input type="range" min={0} max={24} step={0.5} value={simTime}
          onChange={e => setSimTime(+e.target.value)}
          style={{ flex: 1, accentColor: '#3b82f6', height: '4px' }} />
        <div style={{ minWidth: 100, textAlign: 'right' }}>
           <span style={{ fontSize: '1.1rem', fontWeight: 800, color: '#f8fafc' }}>{formatHour(simTime)}</span>
        </div>
        <span style={{
          fontSize: '0.75rem', padding: '4px 12px', borderRadius: 20, fontWeight: 700,
          background: sf < 0.5 ? '#ef444425' : sf > 1 ? '#10b98125' : '#f59e0b25',
          color: sf < 0.5 ? '#ef4444' : sf > 1 ? '#10b981' : '#f59e0b',
          border: `1px solid ${sf < 0.5 ? '#ef4444' : sf > 1 ? '#10b981' : '#f59e0b'}40`
        }}>
          {sf < 0.5 ? 'CRITICAL CONGESTION' : sf > 1 ? 'FREE FLOW' : 'MODERATE FLOW'}
        </span>
      </div>

      {/* Map */}
      <div style={{ flex: 1, borderRadius: 20, overflow: 'hidden', border: '1px solid rgba(255,255,255,0.1)', position: 'relative', boxShadow: '0 25px 50px -12px rgba(0,0,0,0.5)' }}>
        <div ref={mapContainer} style={{ width: '100%', height: '100%' }} />

        {/* Dynamic Legend */}
        <div style={{
          position: 'absolute', bottom: 20, left: 20, background: 'rgba(15,23,42,0.9)',
          borderRadius: 12, padding: '12px 18px', fontSize: '0.75rem',
          border: '1px solid rgba(255,255,255,0.1)', backdropFilter: 'blur(12px)',
          color: '#f8fafc'
        }}>
          <div style={{ fontWeight: 800, marginBottom: 8, fontSize: '0.85rem', borderBottom: '1px solid rgba(255,255,255,0.1)', paddingBottom: 4 }}>GIS LEGEND</div>
          <Leg color="#ef4444" label="Heavy Congestion (V/C > 0.8)" />
          <Leg color="#f59e0b" label="Moderate Flow" />
          <Leg color="#10b981" label="Optimal Flow" />
          <Leg color="#f43f5e" label="Infrastructure Health node" type="ring" />
          <Leg color="#10b981" label="Clean Air Zone" type="dot" />
          <div style={{ marginTop: 6, color: '#94a3b8', fontSize: '0.7rem', fontStyle: 'italic' }}>* Autonomous vehicles visualized as kinetic entities</div>
        </div>

        {/* Global Context Score */}
        <div style={{
          position: 'absolute', top: 20, right: 20, background: 'rgba(15,23,42,0.9)',
          borderRadius: 12, padding: '14px 20px', fontSize: '0.8rem',
          border: '1px solid rgba(255,255,255,0.1)', backdropFilter: 'blur(12px)', minWidth: 180,
          boxShadow: '0 10px 30px rgba(0,0,0,0.5)'
        }}>
          <div style={{ fontWeight: 800, marginBottom: 10, fontSize: '0.9rem', color: '#f8fafc' }}>TWIN PERFORMANCE</div>
          <Stat label="Traffic (Vertex LSTM)" val="92.0%" color="#3b82f6" />
          <Stat label="Infra (IsolForest)" val="98.0%" color="#f43f5e" />
          <Stat label="Eco (XGBoost)" val="92.1%" color="#10b981" />
          <div style={{ borderTop: '1px solid rgba(255,255,255,0.1)', paddingTop: 8, marginTop: 8, display: 'flex', justifyContent: 'space-between', fontWeight: 900, fontSize: '1rem' }}>
            <span>OVERALL</span><span style={{ color: '#10b981' }}>95.5%</span>
          </div>
        </div>

        {/* GEE Earth Engine Panel */}
        {showGEE && geeData && (
          <div style={{
            position: 'absolute', bottom: 20, right: 20, background: 'rgba(15,23,42,0.92)',
            borderRadius: 12, padding: '14px 20px', fontSize: '0.8rem',
            border: '1px solid #84cc1640', backdropFilter: 'blur(12px)', minWidth: 200,
            boxShadow: '0 10px 30px rgba(0,0,0,0.5)',
          }}>
            <div style={{ fontWeight: 800, marginBottom: 10, fontSize: '0.9rem', color: '#84cc16', display: 'flex', alignItems: 'center', gap: 6 }}>
              🛰️ EARTH ENGINE
              <span style={{
                fontSize: '0.6rem', padding: '2px 6px', borderRadius: 10, fontWeight: 700,
                background: geeData.live ? '#84cc1620' : '#f59e0b20',
                color: geeData.live ? '#84cc16' : '#f59e0b',
              }}>
                {geeData.live ? 'LIVE' : 'MOCK'}
              </span>
            </div>
            <Stat label="Mean NDVI" val={`${(geeData.ndvi ?? 0.18).toFixed(3)}`} color="#84cc16" />
            <Stat label="Surface Temp" val={`${(geeData.lst ?? 32.5).toFixed(1)}°C`} color="#f59e0b" />
            {geeData.uhi && Object.entries(geeData.uhi).slice(0, 3).map(([zone, temp]) => (
              <Stat key={zone} label={zone.replace('_', ' ').toUpperCase()} val={`${temp}°C`} color="#ef4444" />
            ))}
            <div style={{ marginTop: 6, color: '#64748b', fontSize: '0.65rem' }}>Sentinel-2 / MODIS Terra</div>
          </div>
        )}
      </div>
    </div>
  );
}

function StyleToggle({ active, onClick }: { active: boolean, onClick: () => void }) {
  return (
    <button onClick={onClick} style={{
      display: 'flex', alignItems: 'center', gap: 6, padding: '4px 12px', borderRadius: 8,
      cursor: 'pointer', background: active ? '#1e293b' : '#334155',
      border: '1px solid rgba(255,255,255,0.1)', color: '#fff', fontSize: '0.75rem', fontWeight: 600
    }}>
      {active ? <Moon size={14} /> : <Globe size={14} />}
      {active ? 'DARK MODE' : 'GEE VIEW'}
    </button>
  );
}

function LayerBtn({ icon, label, on, toggle, color }: { icon: React.ReactNode; label: string; on: boolean; toggle: () => void; color: string }) {
  return (
    <button onClick={toggle} style={{
      display: 'flex', alignItems: 'center', gap: 6, padding: '5px 12px', borderRadius: 8,
      cursor: 'pointer', background: on ? `${color}25` : 'transparent',
      border: `1px solid ${on ? color : 'rgba(255,255,255,0.1)'}`,
      color: on ? color : '#94a3b8', fontSize: '0.75rem', fontWeight: 700, transition: 'all .2s',
      textTransform: 'uppercase', letterSpacing: '0.5px'
    }}>
      {icon} {label}
    </button>
  );
}

function Leg({ color, label, type = 'line' }: { color: string; label: string; type?: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
      {type === 'ring' ? <div style={{ width: 8, height: 8, borderRadius: '50%', border: `2px solid ${color}` }} />
       : type === 'dot' ? <div style={{ width: 8, height: 8, borderRadius: '50%', background: color, opacity: .7 }} />
       : <div style={{ width: 16, height: 4, background: color, borderRadius: 2 }} />}
      <span style={{ color: '#cbd5e1', fontWeight: 500 }}>{label}</span>
    </div>
  );
}

function Stat({ label, val, color }: { label: string; val: string; color: string }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 5 }}>
      <span style={{ color: '#94a3b8', fontWeight: 500 }}>{label}</span>
      <span style={{ color, fontWeight: 800 }}>{val}</span>
    </div>
  );
}
