// Intentionally weak fallback used by the lab. The vulnerability is that the
// sample signing secret is predictable and accepted without any startup check.
// A real application should require a high-entropy secret from the environment.
export const JWT_SECRET = process.env.JWT_SECRET || "your-secret-key";
