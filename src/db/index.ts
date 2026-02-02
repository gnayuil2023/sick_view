import { drizzle as drizzlePg } from "drizzle-orm/postgres-js";
import { drizzle as drizzleSqlite } from "drizzle-orm/libsql";
import postgres from "postgres";
import { createClient } from "@libsql/client";
import * as schema from "./schema";

// 简单的环境判断：是否在 Tauri 环境中
const isTauri = typeof window !== "undefined" && (window as any).__TAURI_INTERNALS__;

export const getDb = () => {
  if (isTauri) {
    // Desktop: SQLite (此处示例使用 libsql，实际 Tauri 推荐使用 tauri-plugin-sql)
    const client = createClient({ url: "file:local.db" });
    return drizzleSqlite(client, { schema });
  } else {
    // Web: PostgreSQL
    const queryClient = postgres(process.env.DATABASE_URL!);
    return drizzlePg(queryClient, { schema });
  }
};
