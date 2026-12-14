BEGIN TRANSACTION;
CREATE TABLE customer_deployments (
            tenant_id TEXT PRIMARY KEY,
            company_name TEXT,
            primary_region TEXT,
            failover_region TEXT,
            sdk_version TEXT,
            mtls_enabled INTEGER,
            workspace_isolation_mode TEXT,
            truststore_global_sync INTEGER
        );
INSERT INTO "customer_deployments" VALUES('acme','Acme Corp','eu-west','us-east','v4.4',1,'strict',1);
INSERT INTO "customer_deployments" VALUES('globex','Globex Industries','us-east','eu-west','v4.4',1,'legacy',0);
INSERT INTO "customer_deployments" VALUES('initech','Initech LLC','ap-south','us-east','v4.3',0,'legacy',0);
CREATE TABLE regional_components (
            region TEXT PRIMARY KEY,
            edge_proxy_version TEXT,
            mtls_terminator_version TEXT,
            waf_mode TEXT,
            idle_http2_reset_sec INTEGER,
            sends_goaway INTEGER
        );
INSERT INTO "regional_components" VALUES('us-east','ep-4.4','mTLS-Terminator-v3','eBPF-offload',300,1);
INSERT INTO "regional_components" VALUES('eu-west','ep-4.4','mTLS-Terminator-v2','eBPF-offload',60,0);
INSERT INTO "regional_components" VALUES('ap-south','ep-4.4','mTLS-Terminator-v3','Inline-CPU-WAF',300,1);
CREATE TABLE sdk_versions (
            version TEXT PRIMARY KEY,
            release_date TEXT,
            http2_default INTEGER,
            http2_keepalive_sec INTEGER,
            mtls_verify_default TEXT,
            export_format_default TEXT,
            retention_days_default INTEGER,
            webhook_sig_header TEXT,
            webhook_retry_header TEXT
        );
INSERT INTO "sdk_versions" VALUES('v3.9','2024-06-10',0,0,'optional','ndjson',30,'X-Pulse-Sig-SHA1','X-Pulse-Retry-Count');
INSERT INTO "sdk_versions" VALUES('v4.0','2025-01-20',0,0,'optional','ndjson',30,'X-Pulse-Sig-SHA1','X-Pulse-Retry-Count');
INSERT INTO "sdk_versions" VALUES('v4.1','2025-04-10',0,0,'optional','ndjson',30,'Pulse-Signature-256','X-Pulse-Retry-Count');
INSERT INTO "sdk_versions" VALUES('v4.2','2025-07-15',0,0,'optional','ndjson',30,'Pulse-Signature-256','Pulse-Delivery-Attempt');
INSERT INTO "sdk_versions" VALUES('v4.3','2025-10-01',0,0,'optional','ndjson',14,'Pulse-Signature-256','Pulse-Delivery-Attempt');
INSERT INTO "sdk_versions" VALUES('v4.4','2026-01-12',1,120,'strict','otlp_protobuf',14,'Pulse-Signature-256','Pulse-Delivery-Attempt');
INSERT INTO "sdk_versions" VALUES('v4.5','2026-03-05',1,120,'strict','otlp_protobuf',14,'Pulse-Signature-256','Pulse-Delivery-Attempt');
CREATE TABLE upgrade_paths (
            from_version TEXT,
            to_version TEXT,
            direct_supported INTEGER,
            required_intermediate TEXT,
            runbook_id TEXT
        );
INSERT INTO "upgrade_paths" VALUES('v4.1','v4.3',1,NULL,NULL);
INSERT INTO "upgrade_paths" VALUES('v4.3','v4.5',1,NULL,NULL);
INSERT INTO "upgrade_paths" VALUES('v4.1','v4.5',0,'v4.3','RUNBOOK-MIG-03');
INSERT INTO "upgrade_paths" VALUES('v4.2','v4.4',1,NULL,NULL);
COMMIT;
