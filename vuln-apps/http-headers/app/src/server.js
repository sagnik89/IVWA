import express from "express";
import dotenv from "dotenv/config";
import path from "path";
import { fileURLToPath } from "url";

const app = express();

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// View Engine
app.set("view engine", "ejs");
app.set("views", path.join(__dirname, "views"));

app.use(express.json());


app.use(express.urlencoded({ extended: true }));
app.use(express.static(path.join(__dirname, "public")));



app.get("/", (req, res) => {
    if (req.headers["x-admin"] === "goated_af") {
      res.set({ FTag: process.env.FLAG_1 });
    } 

    res.render("home");
    
});

app.post("/", (req, res) => {
    if (req.headers["x-admin"] === "goated") {
      res.set({ FTag: process.env.FLAG_2 });
      res.render("home");
    } else {
      res.status(403).send("Forbidden");
    }
});

app.options("/", (req, res) => {
    res.set({ FTag: process.env.FLAG_3 });
    res.render("home");
});

app.trace("/", (req, res) => {
    res.set({
      "ALLOW-POST-HEADER": "X-ADMIN: goated",
      FTag: process.env.FLAG_4,
      "ALLOW-GET-HEADER": "X-ADMIN: goated_af",
    });
    res.render("home");
    
});

app.listen(3000, () => {
  console.log("Server is running on port 3000");
});