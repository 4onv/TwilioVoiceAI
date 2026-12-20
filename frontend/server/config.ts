import path from "node:path";
import { fileURLToPath } from "node:url";
import dotenv from "dotenv";
import {
  BoothMode,
  BoothModeSchema,
  MIN_STATE_TOKEN_LENGTH,
} from "@levi/shared/protocol";

export interface BffConfig {
  mode: BoothMode;
  host: "127.0.0.1";
  port: number;
  stateWsUrl: string;
  stateToken: string;
  allowedOrigins: string[];
  heartbeatMs: number;
  resyncCooldownMs: number;
  maxSubscriberQueue: number;
}

const LOOPBACK_HOSTS = new Set(["127.0.0.1", "localhost", "::1", "[::1]"]);

export function isLoopbackHostname(hostname: string): boolean {
  return LOOPBACK_HOSTS.has(hostname.toLowerCase());
}

export function validateUpstreamWsUrl(rawUrl: string): string {
  let parsed: URL;
  try {
    parsed = new URL(rawUrl);
  } catch {
    throw new Error("STATE_WS_URL must be a valid ws:// or wss:// URL");
  }

  if (parsed.protocol !== "ws:" && parsed.protocol !== "wss:") {
    throw new Error("STATE_WS_URL must use ws:// (loopback only) or wss://");
  }

  if (parsed.protocol === "ws:" && !isLoopbackHostname(parsed.hostname)) {
    throw new Error(
      "Plain ws:// is permitted only for loopback hosts; use wss:// for remote upstreams"
    );
  }

  if (parsed.username || parsed.password) {
    throw new Error("STATE_WS_URL must not embed credentials");
  }

  return parsed.toString();
}

export function envPath(serverDir = path.dirname(fileURLToPath(import.meta.url))): string {
  const root = path.basename(serverDir) === "dist" ? path.dirname(serverDir) : serverDir;
  return path.resolve(root, "..", ".env");
}

export function loadEnvFile(): void {
  dotenv.config({ path: envPath() });
}

export function parseConfig(env: NodeJS.ProcessEnv = process.env): BffConfig {
  const rawMode = (env.BOOTH_MODE ?? "demo").trim();
  const modeResult = BoothModeSchema.safeParse(rawMode);
  if (!modeResult.success) {
    throw new Error(`Invalid BOOTH_MODE "${rawMode}". Expected "demo" or "live".`);
  }
  const mode = modeResult.data;

  const rawPort = (env.PORT ?? "3001").trim();
  const port = Number(rawPort);
  if (!Number.isInteger(port) || port < 0 || port > 65535) {
    throw new Error(`Invalid PORT "${rawPort}". Expected integer 0..65535.`);
  }

  const rawWsUrl = (env.STATE_WS_URL ?? "").trim();
  const rawToken = (env.STATE_TOKEN ?? "").trim();

  let stateWsUrl = "";
  let stateToken = "";

  if (mode === "live") {
    if (!rawWsUrl) {
      throw new Error("Live mode requires STATE_WS_URL");
    }
    stateWsUrl = validateUpstreamWsUrl(rawWsUrl);
    if (rawToken.length < MIN_STATE_TOKEN_LENGTH) {
      throw new Error(
        `Live mode requires STATE_TOKEN of at least ${MIN_STATE_TOKEN_LENGTH} characters`
      );
    }
    stateToken = rawToken;
  }

  const vitePort = 5173;
  const allowedOrigins = [
    `http://127.0.0.1:${vitePort}`,
    `http://localhost:${vitePort}`,
    `http://127.0.0.1:${port}`,
    `http://localhost:${port}`,
  ];

  return {
    mode,
    host: "127.0.0.1",
    port,
    stateWsUrl,
    stateToken,
    allowedOrigins,
    heartbeatMs: 15_000,
    resyncCooldownMs: 2_000,
    maxSubscriberQueue: 64,
  };
}
