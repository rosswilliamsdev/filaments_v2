## MODIFIED Requirements

### Requirement: Tools map one-to-one onto API routes
The MCP server SHALL expose exactly these twelve tools, each calling one API route with the service token:
- `create_filament` (POST `/api/filaments`)
- `search_filaments` (GET `/api/filaments`)
- `get_filament` (GET `/api/filaments/{id}`)
- `update_filament` (PATCH `/api/filaments/{id}`)
- `delete_filament` (DELETE `/api/filaments/{id}`)
- `list_tags` (GET `/api/tags`)
- `merge_tags` (POST `/api/tags/merge`)
- `set_tag_theme` (POST `/api/themes/assign`)
- `rename_theme` (POST `/api/themes/rename`)
- `get_writing_guide` (GET `/api/guide`)
- `update_writing_guide` (PUT `/api/guide`)
- `list_dictations` (GET `/api/dictations`)

The server SHALL NOT access the database or import Django.

#### Scenario: Tool list
- **WHEN** a client lists the server's tools
- **THEN** it sees exactly the twelve tools above, marked as follows:
  - read-only: `search_filaments`, `get_filament`, `list_tags`, `get_writing_guide` and `list_dictations`;
  - explicitly non-destructive, so they never need confirmation: `create_filament`, `set_tag_theme` and `rename_theme` (the last two also idempotent);
  - destructive: `update_filament`, `delete_filament`, `merge_tags` and `update_writing_guide`.

#### Scenario: Token sent
- **WHEN** any tool calls the API
- **THEN** the request carries `Authorization: Bearer <FILAMENTS_API_TOKEN>`
