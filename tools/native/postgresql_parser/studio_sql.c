/*
 * ScratchBird Studio: the functions of libpg_query that Studio calls, as one small interface.
 *
 * Copyright (C) 2013 - 2026, The pgAdmin Development Team
 * This software is released under the PostgreSQL Licence
 *
 * Only these functions are visible in the library, so the names of PostgreSQL inside it cannot meet the same names in another library of the program.
 * Every answer is one block that the caller gives back with studio_sql_release. Text goes in and comes out as UTF-8.
 */
#include <stdlib.h>
#include <string.h>

#include "pg_query.h"

#if defined(_WIN32)
#define STUDIO_EXPORT __declspec(dllexport)
#else
#define STUDIO_EXPORT __attribute__((visibility("default")))
#endif

#define STUDIO_SQL_VERSION 1

typedef struct {
	char *data;        /* the answer, or NULL */
	uint64_t length;   /* its length in bytes */
	char *error;       /* what the parser says is wrong, or NULL */
	int32_t position;  /* where, counted in characters from 1; 0 when it does not say */
} StudioAnswer;

static StudioAnswer *answer(const char *data, size_t length, const PgQueryError *error)
{
	StudioAnswer *made = calloc(1, sizeof(StudioAnswer));

	if (made == NULL)
		return NULL;
	if (error != NULL) {
		const char *message = error->message != NULL ? error->message : "";

		made->error = malloc(strlen(message) + 1);
		if (made->error != NULL)
			strcpy(made->error, message);
		made->position = error->cursorpos;
	} else if (data != NULL) {
		made->data = malloc(length + 1);
		if (made->data != NULL) {
			memcpy(made->data, data, length);
			made->data[length] = '\0';
			made->length = length;
		}
	}
	if (made->error == NULL && made->data == NULL) {       /* no memory, or an answer that says nothing: never a silent success */
		free(made);
		return NULL;
	}
	return made;
}

STUDIO_EXPORT int32_t studio_sql_version(void)
{
	return STUDIO_SQL_VERSION;
}

STUDIO_EXPORT const char *studio_sql_postgresql(void)
{
	return PG_VERSION;
}

STUDIO_EXPORT StudioAnswer *studio_sql_parse(const char *text, int32_t options)
{
	PgQueryProtobufParseResult result = pg_query_parse_protobuf_opts(text, options);
	StudioAnswer *made = answer(result.parse_tree.data != NULL ? result.parse_tree.data : "", result.parse_tree.len, result.error);

	pg_query_free_protobuf_parse_result(result);
	return made;
}

STUDIO_EXPORT StudioAnswer *studio_sql_parse_json(const char *text, int32_t options)
{
	PgQueryParseResult result = pg_query_parse_opts(text, options);
	StudioAnswer *made = answer(result.parse_tree, result.parse_tree != NULL ? strlen(result.parse_tree) : 0, result.error);

	pg_query_free_parse_result(result);
	return made;
}

STUDIO_EXPORT StudioAnswer *studio_sql_parse_plpgsql(const char *text, int32_t options, int32_t body_options)
{
	PgQueryPlpgsqlParseResult result = pg_query_parse_plpgsql_opts(text, options, body_options);
	StudioAnswer *made = answer(result.plpgsql_funcs, result.plpgsql_funcs != NULL ? strlen(result.plpgsql_funcs) : 0, result.error);

	pg_query_free_plpgsql_parse_result(result);
	return made;
}

STUDIO_EXPORT StudioAnswer *studio_sql_write(const char *tree, uint64_t length)
{
	PgQueryProtobuf given;
	PgQueryDeparseResult result;
	StudioAnswer *made;

	given.data = (char *) tree;
	given.len = (size_t) length;
	result = pg_query_deparse_protobuf(given);
	made = answer(result.query, result.query != NULL ? strlen(result.query) : 0, result.error);
	pg_query_free_deparse_result(result);
	return made;
}

STUDIO_EXPORT void studio_sql_release(StudioAnswer *made)
{
	if (made == NULL)
		return;
	free(made->data);
	free(made->error);
	free(made);
}
