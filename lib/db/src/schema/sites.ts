import { pgTable, text, timestamp } from "drizzle-orm/pg-core";

export const sitesTable = pgTable("sites", {
  id: text("id").primaryKey(),
  html: text("html").notNull(),
  createdAt: timestamp("created_at").defaultNow().notNull(),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
});

export type Site = typeof sitesTable.$inferSelect;
export type InsertSite = typeof sitesTable.$inferInsert;
