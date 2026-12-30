import bcrypt from "bcrypt";
import jwt from "jsonwebtoken";
import { JWT_SECRET } from "../config.js";
import { db } from "../db/database.js";

// Prepared statements can be reused across requests.
const findUserByUsername = db.prepare("SELECT id FROM users WHERE username = ?");
const findUserByEmail = db.prepare("SELECT id FROM users WHERE email = ?");
const findLoginUser = db.prepare("SELECT id, password FROM users WHERE username = ?");
const insertUser = db.prepare(
  "INSERT INTO users (username, password, email) VALUES (?, ?, ?)"
);

export async function getRegister(req, res) {
  res.render("register", {
    error: null,
    username: "",
    email: "",
  });
}

export async function postRegister(req, res, next) {
  try {
    const { username, password, email } = req.body;

    // Validation
    if (!username || !password || !email) {
      return res.status(400).render("register", {
        error: "All fields are required",
        username,
        email,
      });
    }

    // Check username
    if (findUserByUsername.get(username)) {
      return res.status(400).render("register", {
        error: "Username already exists",
        username,
        email,
      });
    }

    // Check email
    if (findUserByEmail.get(email)) {
      return res.status(400).render("register", {
        error: "Email already exists",
        username,
        email,
      });
    }

    // Hash password
    const hashedPassword = await bcrypt.hash(password, 10);

    // Insert user
    insertUser.run(username, hashedPassword, email);

    return res.redirect("/auth/login");
  } catch (err) {
    next(err);
  }
}

export async function getLogin(req, res) {
  res.render("login", {
    error: null,
    username: "",
  });
}

export async function postLogin(req, res, next) {
  const { username, password } = req.body;

  // Validation
  if (!username || !password) {
    return res.status(400).render("login", {
      error: "All fields are required",
      username,
    });
  }

  try {
    // Check user
    const user = findLoginUser.get(username);

    if (!user) {
      return res.status(400).render("login", {
        error: "Invalid username or password",
        username,
      });
    }

    // Check password
    const isMatch = await bcrypt.compare(password, user.password);
    if (!isMatch) {
      return res.status(400).render("login", {
        error: "Invalid username or password",
        username,
      });
    }

    // Intentionally trust the token's id claim on later requests.
    const token = jwt.sign(
      { id: user.id, username: username },
      JWT_SECRET,
      { expiresIn: "1h" },
    );

    res.cookie("auth-token", token, { httpOnly: true });

    return res.redirect(`/dashboard/${user.id}`);
  } catch (err) {
    next(err);
  }
}

export async function getLogout(req, res) {
  res.clearCookie("auth-token");
  res.redirect("/auth/login");
}
