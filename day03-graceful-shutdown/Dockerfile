FROM node:22-alpine
WORKDIR /app

COPY package*.json ./
RUN npm ci --omit=dev
COPY server.js ./

# Listen on every interface inside the container, or the kubelet's probes can't reach it
ENV HOST=0.0.0.0 PORT=3000 NODE_ENV=production
USER node
EXPOSE 3000

# Exec form, and node directly: Node runs as PID 1 and receives SIGTERM itself.
# "npm start" (or the shell form CMD node server.js) puts npm or sh in front, which doesn't pass SIGTERM on.
CMD ["node", "server.js"]
