import jwt from "jsonwebtoken";
import { JWT_SECRET } from "../config.js";

export function verifyToken(req, res, next) {
  const token = req.cookies["auth-token"];

  if (!token) {
    return res.redirect("/auth/login");
  }

  try {
    const decoded = jwt.verify(token, JWT_SECRET);

    req.user = decoded;

    next();
  } catch (err) {
    return res.redirect("/auth/login");
  }
}
