export type Point = [number, number];

export type GeometryType = "point" | "polygon" | "polyline";

export interface AtlasLayerView {
  id: string;
  name: string;
  kind: string;
  color: string;
  visible: boolean;
}

export interface AtlasFeatureView {
  entityId: string;
  layerId: string;
  geometryType: GeometryType;
  coordinates: Point | Point[];
  name: string;
  entityType: string;
  summary?: string | null;
  canonStatus: string;
  color?: string | null;
}

export interface AtlasRouteView {
  id: string;
  sourceEntityId: string;
  targetEntityId: string;
  label?: string | null;
}

export interface AtlasMapView {
  width: number;
  height: number;
  unitLabel: string;
  backgroundUrl?: string | null;
}

export type AtlasTool = "select" | "place" | "territory" | "route";
