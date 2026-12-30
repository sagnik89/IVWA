import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { DatabaseSync } from "node:sqlite";
import bcrypt from "bcrypt";

// Resolve paths relative to this file so the database works both inside the
// Docker container (/app/data/jwt-idor.db) and during local development.
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const defaultDataDirectory = path.resolve(__dirname, "..", "..", "data");
const databasePath = process.env.DB_PATH || path.join(defaultDataDirectory, "jwt-idor.db");

// The container starts with an empty data directory, so create it on first run.
fs.mkdirSync(path.dirname(databasePath), { recursive: true });

// Node's built-in SQLite driver is synchronous. That is sufficient for this
// single-process lab and removes the need for a separate database container.
export const db = new DatabaseSync(databasePath);

db.exec(`
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL
  );
`);

// Seed the protected administrator as user id 1. The password is random and
// discarded, so the account cannot be reached through the login form; it is
// meant to be reached by forging a JWT with the weak sample secret.
function seedAdminAccount() {
  const existingAdmin = db.prepare("SELECT id FROM users WHERE id = 1").get();
  if (existingAdmin) {
    return;
  }

  const randomPassword = crypto.randomBytes(32).toString("hex");
  const passwordHash = bcrypt.hashSync(randomPassword, 10);

  db.prepare(
    "INSERT INTO users (id, username, password, email) VALUES (?, ?, ?, ?)"
  ).run(1, "admin", passwordHash, "admin@ivwa.local");
}

seedAdminAccount();
