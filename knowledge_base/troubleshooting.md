# DataFlow Troubleshooting Guide

## Pipeline Won't Start
1. Check connector credentials — re-authenticate if expired
2. Verify source system is reachable (firewall rules, IP whitelist)
3. Check for schema changes in source — reset schema if needed
4. Review error logs in Dashboard → Pipelines → [name] → Logs

## Sync is Slow
- Large initial syncs are normal — check progress bar
- Consider switching to incremental mode vs full refresh
- Check source system rate limits
- Upgrade plan for higher concurrency

## Data Not Appearing in Destination
1. Confirm destination credentials have write permissions
2. Check for transformation errors in logs
3. Verify destination table schema matches source
4. For BigQuery: check quota limits

## Authentication Errors
- Re-connect the source/destination connector
- Ensure OAuth tokens haven't expired
- For databases: verify IP whitelist includes DataFlow IPs (list at docs.dataflow.io/ips)

## Common Error Codes
- DF-401: Authentication failed — re-connect connector
- DF-429: Rate limit hit — reduce sync frequency
- DF-503: Source temporarily unavailable — check source system status
- DF-001: Schema conflict — reset destination schema

## Getting More Help
- Docs: docs.dataflow.io
- Status page: status.dataflow.io
- Support: support@dataflow.io (Pro+) or community.dataflow.io (Starter)
