import express from 'express';
import path from 'path';
import cookieParser from 'cookie-parser';
import dotenv from 'dotenv/config.js';
import { fileURLToPath } from 'url';



const app = express();

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

app.set('view engine', 'ejs');
app.set('views', path.join(__dirname, 'views'));


app.use(express.urlencoded({ extended: false }));
app.use(cookieParser()); // intentionally unsigned cookies


const FLAG = process.env.FLAG || 'test{flag}';


app.get('/', (req, res) => {
return res.redirect('/login');
});

app.get('/login', (req, res) => {
res.render('login', { error: null });
});


// Fake authentication
app.post('/login', (req, res) => {
const { username, password } = req.body;


// Deliberately weak auth check
	if (username === 'guest' && password === 'guest') {
	
		res.cookie("auth-token", "NjcgNzUgNjUgNzMgNzQ"); // <-- attacker target
		
	return res.redirect('/dashboard');
}


	return res.render('login', { error: 'Invalid credentials' });
	
});

app.get('/dashboard', (req, res) => {
	const token = req.cookies["auth-token"];


	if (!token) {
		return res.redirect('/login');
	}


	// Vulnerability: trusting client-controlled cookie for authorization
	const validToken = req.cookies["auth-token"] === "NjEgNjQgNmQgNjkgNmU";


	if (validToken) {
		return res.render('flag', { flag: FLAG });
	}
	else if (token === 'NjcgNzUgNjUgNzMgNzQ') {
		return res.render('dashboard', { user: "guest" });
	}
	else {
		return res.redirect('/login');
	}


	});


	app.listen(3000, () => {
	console.log('Server running on http://localhost:3000');
});