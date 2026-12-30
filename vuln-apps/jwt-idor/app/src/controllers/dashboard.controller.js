import { db } from "../db/database.js";

const findUserById = db.prepare(
  "SELECT id, username, email FROM users WHERE id = ?"
);

export async function getDashboard(req, res, next) {
  try {
    const urlParamId = Number(req.params.id);
    const userId = req.user.id;

    // The ownership check trusts the id claim inside the JWT.
    if (urlParamId !== userId) {
      return res.status(403).render("fake", { error: null, email: null, id: null });
    }

    // Fetch user data from SQLite.
    const user = findUserById.get(userId);

    if (!user) {
      return res.status(404).render("dashboard", { error: "User not found", user: null, flag: null });
    }

    // The flag belongs to the seeded administrator account (id 1).
    const flag = user.id === 1 ? process.env.FLAG || null : null;

    return res.render("dashboard", { error: null, user, flag });
  } catch (err) {
    next(err);
  }
}
