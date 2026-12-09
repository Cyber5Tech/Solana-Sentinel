export type BackendHealthStatus = "ok";

export interface BackendHealthResponse {
  service: string;
  version: string;
  status: BackendHealthStatus;
  timestamp: string;
}

export interface BackendHealthErrorResponse {
  error: string;
}
