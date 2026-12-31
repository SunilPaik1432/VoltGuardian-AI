CREATE TABLE fleet (id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, data TEXT NOT NULL);
CREATE TABLE audit (seq INTEGER PRIMARY KEY, incident INTEGER NOT NULL, actor TEXT NOT NULL, message TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX incident_history ON audit(incident,seq);
CREATE TABLE commands (request_id TEXT PRIMARY KEY, payload TEXT NOT NULL, result TEXT NOT NULL);

