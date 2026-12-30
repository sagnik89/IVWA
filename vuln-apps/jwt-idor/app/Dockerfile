# Use official Node.js image
FROM node:22-alpine

# Create app directory
WORKDIR /app

# Copy dependency files first for better layer caching
COPY package*.json ./

# Install production dependencies
RUN npm ci --omit=dev

# Copy application source
COPY . .

# The SQLite database lives in /app/data. Create it and give the unprivileged
# node user ownership of the application files so SQLite can write there.
RUN mkdir -p /app/data && chown -R node:node /app

USER node

# Expose application port
EXPOSE 3000

# Start the application (the flag suppresses Node's SQLite experimental warning)
CMD ["node", "--disable-warning=ExperimentalWarning", "src/server.js"]
