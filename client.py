import asyncio
from typing import Any, AsyncGenerator, Optional
import httpx
from loguru import logger
from port_ocean.utils import http_async_client


class GitHubClient:
    def __init__(self, github_token: str, organization: Optional[str] = None,
                 base_url: str = "https://api.github.com") -> None:
        self.github_token = github_token
        self.organization = organization
        self.base_url = base_url
        self.client = http_async_client
        self.client.headers.update({
            "Authorization": f"token {github_token}",
            "Accept": "application/vnd.github.v3+json"
        })
        self.client.timeout = httpx.Timeout(30)
        self._semaphore = asyncio.Semaphore(10)

    async def _send_api_request(
            self,
            method: str,
            url: str,
            params: Optional[dict[str, Any]] = None,
    ) -> Any:
        try:
            async with self._semaphore:
                response = await self.client.request(
                    method=method,
                    url=url,
                    params=params
                )

                # Handle rate limiting
                if response.status_code == 429:
                    retry_after = int(response.headers.get("X-RateLimit-Reset", "60"))
                    logger.warning(f"Rate limited. Waiting {retry_after} seconds")
                    await asyncio.sleep(retry_after)
                    return await self._send_api_request(method, url, params)

                response.raise_for_status()
                return response.json()

        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error {e.response.status_code} for {url}")
            raise

    async def get_all_repositories(
            self, params: Optional[dict[str, Any]] = None
    ) -> AsyncGenerator[list[dict[str, Any]], None]:
        """Get paginated repositories for authenticated user or specified organization"""
        if self.organization:
            url = f"{self.base_url}/orgs/{self.organization}/repos"
            logger.info(f"Fetching repositories for organization: {self.organization}")
        else:
            url = f"{self.base_url}/user/repos"
            logger.info("Fetching repositories for authenticated user")

        page = 1
        per_page = 100

        while True:
            current_params = {"page": page, "per_page": per_page}
            if params:
                current_params.update(params)

            logger.info(f"Fetching repositories page {page}")
            repositories = await self._send_api_request("GET", url, current_params)

            if not repositories:
                break

            yield repositories

            if len(repositories) < per_page:
                break

            page += 1

    async def get_all_pull_requests(
        self, params: Optional[dict[str, Any]] = None
    ) -> AsyncGenerator[list[dict[str, Any]], None]:
        """
        Get all pull requests across accessible repositories using the Search API.

        Yields lists of PR-like issue dicts (as returned by /search/issues -> 'items').
        Notes:
        - Search API results are capped by GitHub at 1000 items; we stop if we hit that limit.
        - 'params' can contain:
            - state: "open" | "closed" | "all" (default "open")
            - since: ISO date string (YYYY-MM-DD or full ISO). We use it for updated:>= filter.
            - per_page: results per page (max 100)
            - sort: search sort (default "updated")
            - order: "asc" or "desc" (default "desc")
            - repo: "owner/repo" to restrict to a single repo
            - author, head, base, etc. can be provided and will be appended to the search query if present.
        """
        url = f"{self.base_url}/search/issues"
        page = 1
        per_page = 100
        if params and isinstance(params.get("per_page"), int):
            per_page = min(100, max(1, params["per_page"]))

        # Build search query for pull requests
        query_parts = ["is:pr"]

        # If the client was initialized with an organization, scope to it by default
        if self.organization:
            query_parts.append(f"org:{self.organization}")

        if params:
            state = params.get("state")
            if state and state != "all":
                query_parts.append(f"is:{state}")

            since = params.get("since")
            if since:
                # use date prefix YYYY-MM-DD
                query_parts.append(f"updated:>={since[:10]}")

            # allow repo-specific search override (repo:owner/name)
            repo = params.get("repo")
            if repo:
                query_parts.append(f"repo:{repo}")

            # allow other common search qualifiers if the user supplied them
            for key in ("author", "head", "base"):
                v = params.get(key)
                if v:
                    # head in search accepts user:branch or user:ref
                    query_parts.append(f"{key}:{v}")

        query = " ".join(query_parts).strip()
        logger.debug("GitHub PR search query: %s", query)

        sort = (params or {}).get("sort", "updated")
        order = (params or {}).get("order", "desc")

        # GitHub search API returns at most 1000 results. Stop if page * per_page exceeds 1000.
        max_results_cap = 1000

        while True:
            current_params = {
                "q": query,
                "page": page,
                "per_page": per_page,
                "sort": sort,
                "order": order,
            }

            logger.info("Fetching pull requests page %s (per_page=%s)", page, per_page)
            response = await self._send_api_request("GET", url, current_params)

            if not isinstance(response, dict):
                logger.error("Unexpected response format from GitHub: %r", response)
                break

            items = response.get("items", []) or []
            if not items:
                # no results / no more results
                break

            yield items

            # stop when fewer than requested items were returned (end), or we've reached GitHub search cap
            if len(items) < per_page:
                break

            # enforce search API 1000-result limit guard
            if page * per_page >= max_results_cap:
                logger.warning("Reached GitHub search cap (1000 items). Stopping further pagination.")
                break

            page += 1

    async def get_all_issues(
            self, params: Optional[dict[str, Any]] = None
    ) -> AsyncGenerator[list[dict[str, Any]], None]:
        """Get all issues across accessible repositories (excludes pull requests)"""
        url = f"{self.base_url}/search/issues"
        page = 1
        per_page = 100

        # Build search query for issues only
        query_parts = ["is:issue"]
        # If the client was initialized with an organization, scope to it by default
        if self.organization:
            query_parts.append(f"org:{self.organization}")

        if params:
            if params.get("state") and params["state"] != "all":
                query_parts.append(f"is:{params['state']}")

            if params.get("since"):
                query_parts.append(f"updated:>={params['since'][:10]}")


        query = " ".join(query_parts)

        while True:
            current_params = {
                "q": query,
                "page": page,
                "per_page": per_page,
                "sort": "updated"
            }

            logger.info(f"Fetching issues page {page}")
            response = await self._send_api_request("GET", url, current_params)

            issues = response.get("items", [])
            if not issues:
                break

            yield issues

            if len(issues) < per_page:
                break

            page += 1

    async def get_all_files(
            self, file_patterns: Optional[list[str]] = None
    ) -> AsyncGenerator[list[dict[str, Any]], None]:
        """Get files across accessible repositories using search"""
        if not file_patterns:
            file_patterns = [".md", ".json", ".yaml", ".yml"]

        # Search for files by extension
        for pattern in file_patterns:
            url = f"{self.base_url}/search/code"
            page = 1
            per_page = 100
            query_parts = [f"extension:{pattern.replace('.', '')}"]
            if self.organization:
                query_parts.append(f"org:{self.organization}")

            # Build search query for files
            query = " ".join(query_parts)

            while True:
                current_params = {
                    "q": query,
                    "page": page,
                    "per_page": per_page
                }

                logger.info(f"Fetching {pattern} files page {page}")
                response = await self._send_api_request("GET", url, current_params)

                files = response.get("items", [])
                if not files:
                    break

                # Enhance files with content
                enhanced_files = []
                for file in files:
                    try:
                        file_content = await self._get_file_content(
                            file["repository"]["owner"]["login"],
                            file["repository"]["name"],
                            file["path"]
                        )
                        if file_content:
                            file.update(file_content)
                            enhanced_files.append(file)
                    except Exception as e:
                        logger.warning(f"Failed to get content for {file['path']}: {e}")

                if enhanced_files:
                    yield enhanced_files

                if len(files) < per_page:
                    break

                page += 1

    async def _get_file_content(self, repo_owner: str, repo_name: str, file_path: str) -> Optional[dict]:
        """Get file content and metadata"""
        try:
            url = f"{self.base_url}/repos/{repo_owner}/{repo_name}/contents/{file_path}"
            file_data = await self._send_api_request("GET", url)

            if file_data.get("encoding") == "base64":
                import base64
                content = base64.b64decode(file_data["content"]).decode("utf-8")
                return {
                    "raw_content": content,
                    "size": file_data.get("size", 0),
                    "sha": file_data.get("sha", "")
                }
        except Exception as e:
            logger.warning(f"Failed to get content for {file_path}: {e}")
            return None

    def _is_text_file(self, filename: str) -> bool:
        """Check if file is a text file we want to ingest"""
        text_extensions = [
            ".md", ".txt", ".json", ".yaml", ".yml", ".py", ".js", ".ts",
            ".html", ".css", ".xml", ".toml", ".ini", ".cfg", ".conf"
        ]
        return any(filename.lower().endswith(ext) for ext in text_extensions) or \
            filename.lower() in ["readme", "license", "dockerfile", "makefile"]

    async def create_webhooks(self, app_host: str) -> None:
        """Create webhooks for real-time updates"""
        webhook_url = f"{app_host}/integration/webhook"

        # Get repositories to create webhooks for
        async for repositories in self.get_paginated_repositories():
            for repo in repositories:
                repo_owner = repo["owner"]["login"]
                repo_name = repo["name"]

                try:
                    # Check existing webhooks
                    existing_webhooks_url = f"{self.base_url}/repos/{repo_owner}/{repo_name}/hooks"
                    existing_webhooks = await self._send_api_request("GET", existing_webhooks_url)

                    # Check if our webhook already exists
                    webhook_exists = any(
                        hook.get("config", {}).get("url") == webhook_url
                        for hook in existing_webhooks
                    )

                    if webhook_exists:
                        logger.info(f"Webhook already exists for {repo_owner}/{repo_name}")
                        continue

                    # Create webhook
                    webhook_data = {
                        "name": "web",
                        "active": True,
                        "events": ["push", "pull_request", "issues", "repository"],
                        "config": {
                            "url": webhook_url,
                            "content_type": "json",
                            "insecure_ssl": "0"
                        }
                    }

                    create_webhook_url = f"{self.base_url}/repos/{repo_owner}/{repo_name}/hooks"
                    await self._send_api_request("POST", create_webhook_url, json=webhook_data)
                    logger.info(f"Created webhook for {repo_owner}/{repo_name}")

                except Exception as e:
                    logger.warning(f"Failed to create webhook for {repo_owner}/{repo_name}: {e}")
