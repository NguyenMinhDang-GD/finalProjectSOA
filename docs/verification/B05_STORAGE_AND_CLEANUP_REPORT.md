# B05 Storage and Cleanup Report

## 1. Windows C: Drive & Docker Usage

| Stage | C: Free Space | Docker Images | Active Containers | Local Volumes | Build Cache |
|---|---|---|---|---|---|
| **Preflight (Start of B05)** | `10.39 GB` | `31` (`4.703 GB`, `4.808 MB` reclaimable) | `13` (owner `finalprojectsoa` stack) | `15` (`1.107 GB`, `738.1 MB` reclaimable) | `80` (`1.436 GB`, `553.7 MB` reclaimable) |
| **After `verify-b05.ps1` + Cleanup** | `10.17 GB` | `37` (`4.706 GB`, `8.044 MB` reclaimable) | `13` (owner `finalprojectsoa` stack) | `15` (`1.108 GB`, `738.1 MB` reclaimable) | `84` (`1.442 GB`, `556 MB` reclaimable) |

## 2. Cleanup & Resource Protection Guarantees
- All `pkb-test` (`docker-compose.test.yml`) and `pkb-prod-test` (`docker-compose.prod.yml`) containers, networks, and volumes were torn down cleanly in `try/finally` blocks (`down -v --remove-orphans`).
- Owner `finalprojectsoa` (`pkb-*`) containers and volumes (`finalprojectsoa_pg_data`, `finalprojectsoa_prom_data`, `finalprojectsoa_grafana_data`) were never stopped, removed, or migrated.
- No destructive global prune (`docker system prune -a --volumes`, `docker volume prune -a`) was executed.
