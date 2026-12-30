import express from "express";
import { getRegister, postRegister } from "../controllers/auth.controller.js";
import { getLogin, postLogin, getLogout } from "../controllers/auth.controller.js";

const router = express.Router();

router.get("/register", getRegister);
router.post("/register", postRegister);

router.get("/login", getLogin);
router.post("/login", postLogin);

router.get("/logout", getLogout);

export default router;