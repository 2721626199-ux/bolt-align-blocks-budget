/* Deterministic in-memory SQL workload; database engine is upstream SQLite. */
#include "sqlite3.h"
#include <stdio.h>
#include <stdlib.h>

static void sql(sqlite3 *db, const char *text) {
  char *error = NULL;
  if (sqlite3_exec(db, text, NULL, NULL, &error) != SQLITE_OK) {
    fprintf(stderr, "%s\n", error);
    sqlite3_free(error);
    exit(2);
  }
}

int main(int argc, char **argv) {
  int rounds = argc > 1 ? atoi(argv[1]) : 15;
  unsigned seed = argc > 2 ? (unsigned)strtoul(argv[2], NULL, 10) : 17;
  sqlite3 *db = NULL;
  if (rounds < 1 || sqlite3_open(":memory:", &db) != SQLITE_OK)
    return 2;
  sql(db, "CREATE TABLE t(id INTEGER PRIMARY KEY, k INTEGER, v TEXT);");
  char query[512];
  snprintf(query, sizeof(query),
           "WITH RECURSIVE n(x) AS (VALUES(1) UNION ALL SELECT x+1 FROM n "
           "WHERE x<100000) INSERT INTO t SELECT x,(x*%u)%%1009,"
           "printf('value-%%08d',x) FROM n; CREATE INDEX ik ON t(k);", seed);
  sql(db, query);
  sqlite3_int64 checksum = 0;
  for (int i = 0; i < rounds; ++i) {
    sqlite3_stmt *stmt = NULL;
    const char *q = "SELECT k, sum(id), count(*) FROM t WHERE k BETWEEN ?1 AND ?2 "
                    "GROUP BY k ORDER BY sum(id) DESC";
    if (sqlite3_prepare_v2(db, q, -1, &stmt, NULL) != SQLITE_OK)
      return 3;
    sqlite3_bind_int(stmt, 1, i % 7);
    sqlite3_bind_int(stmt, 2, 1000 - i % 11);
    int status;
    while ((status = sqlite3_step(stmt)) == SQLITE_ROW)
      checksum += sqlite3_column_int64(stmt, 1) ^ sqlite3_column_int64(stmt, 2);
    if (status != SQLITE_DONE)
      return 4;
    sqlite3_finalize(stmt);
  }
  printf("sqlite-checksum=%lld\n", (long long)checksum);
  sqlite3_close(db);
  return 0;
}
