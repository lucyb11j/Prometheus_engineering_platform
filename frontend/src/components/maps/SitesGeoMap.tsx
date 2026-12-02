import React, { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { ThemeColors, useTheme } from "../../theme";
import { DigitalTwinSite } from "../../types/api";
import { formatUsd } from "../../utils/format";

interface SitesGeoMapProps {
  sites: DigitalTwinSite[];
  height?: number;
}

const TILE_URLS = {
  light: "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
  dark: "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
} as const;

export const SitesGeoMap: React.FC<SitesGeoMapProps> = ({ sites, height = 340 }) => {
  const { mode } = useTheme();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tileRef = useRef<L.TileLayer | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [-16.5, -68.0],
      zoom: 3,
      scrollWheelZoom: false,
      attributionControl: true,
    });
    const tiles = L.tileLayer(TILE_URLS[mode], {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      subdomains: "abcd",
      maxZoom: 18,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    tileRef.current = tiles;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapRef.current = null;
      tileRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  // Sincronizar tiles del mapa con el tema Claro / Oscuro del centralizador
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (tileRef.current) {
      map.removeLayer(tileRef.current);
    }
    tileRef.current = L.tileLayer(TILE_URLS[mode], {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      subdomains: "abcd",
      maxZoom: 18,
    }).addTo(map);
  }, [mode]);

  // Renderizar marcadores de sitios con colores semánticos y auto-encuadre
  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();
    const coords: [number, number][] = [];

    for (const site of sites) {
      const lat = site.latitude;
      const lon = site.longitude;
      if (lat == null || lon == null) continue;
      coords.push([lat, lon]);

      const color =
        site.site_status === "Healthy"
          ? ThemeColors.status.success.main
          : site.site_status === "At Risk"
          ? ThemeColors.status.warning.main
          : ThemeColors.status.danger.main;

      // Halo translúcido + marcador principal
      L.circleMarker([lat, lon], {
        radius: 14,
        color,
        weight: 1,
        fillColor: color,
        fillOpacity: 0.2,
      }).addTo(group);

      const marker = L.circleMarker([lat, lon], {
        radius: 7,
        color: ThemeColors.surface.canvas,
        weight: 2,
        fillColor: color,
        fillOpacity: 0.95,
      }).addTo(group);

      marker.bindTooltip(`${site.city} (${site.site_health_score}%)`, {
        direction: "top",
        offset: [0, -8],
      });

      marker.bindPopup(
        `<div style="font-family:Inter,sans-serif;font-size:12px;min-width:170px">
          <strong style="font-size:13px">${site.site_name}</strong><br/>
          <span style="color:${ThemeColors.text.muted}">${site.city}, ${site.country}</span><br/>
          <hr style="border:none;border-top:1px solid ${ThemeColors.border.default};margin:6px 0"/>
          <div>Salud Sitio: <strong style="color:${color}">${site.site_health_score}% (${site.site_status})</strong></div>
          <div>Proyectos: <strong>${site.project_count}</strong> · SPI: <strong>${site.avg_site_spi}</strong></div>
          <div>Presupuesto: <strong>${formatUsd(site.site_budget)}</strong></div>
          <div style="font-size:10px;color:${ThemeColors.text.muted};margin-top:4px">GPS: ${lat.toFixed(2)}, ${lon.toFixed(2)}</div>
        </div>`
      );
    }

    if (coords.length > 0) {
      const bounds = L.latLngBounds(coords);
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 6 });
    }
  }, [sites]);

  return (
    <div
      ref={containerRef}
      style={{
        width: "100%",
        height,
        borderRadius: 8,
        overflow: "hidden",
        border: "1px solid var(--border)",
        background: "var(--surface-muted)",
        zIndex: 1,
      }}
    />
  );
};
