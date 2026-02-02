import { pgTable, serial, text, timestamp } from "drizzle-orm/pg-core";
import { sqliteTable, integer, text as sqliteText } from "drizzle-orm/sqlite-core";

// 这是一个示例：如何定义兼容 PostgreSQL (Web) 和 SQLite (Desktop) 的 Schema
// 在实际开发中，可以通过 AI 辅助快速生成复杂的表结构

export const users = pgTable("users", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  email: text("email").notNull().unique(),
  createdAt: timestamp("created_at").defaultNow(),
});

export const usersSqlite = sqliteTable("users", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  name: sqliteText("name").notNull(),
  email: sqliteText("email").notNull().unique(),
  createdAt: integer("created_at", { mode: "timestamp" }).default(new Date()),
});
