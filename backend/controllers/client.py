import requests

from django.conf import settings


class ControllerError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class ZTClient:
    """ZeroTier-compatible local controller REST client (SPEC §R R1-R6)."""

    def __init__(self, uri, token):
        self.uri = uri.rstrip("/")
        self.headers = {"X-ZT1-AUTH": token}
        self.timeout = settings.CONTROLLER_TIMEOUT

    def _request(self, method, path, data=None):
        try:
            r = requests.request(
                method, self.uri + path, headers=self.headers, json=data, timeout=self.timeout
            )
        except requests.RequestException as exc:
            raise ControllerError(f"controller_unreachable: {exc}") from exc
        payload = None
        try:
            payload = r.json()
        except ValueError:
            payload = None
        if r.status_code >= 400:
            raise ControllerError(f"controller_http_{r.status_code}", r.status_code)
        return payload

    def status(self):
        return self._request("GET", "/status") or {}

    def controller_id(self):
        return self.status().get("address")

    def create_network(self, name):
        node = self.controller_id()
        if not node:
            raise ControllerError("controller_no_node_id")
        # ZeroTier assigns the 16-hex network id from the controller node id prefix.
        return self._request(
            "POST", f"/controller/network/{node}______", {"name": name, "private": True}
        )

    def delete_network(self, network_id):
        return self._request("DELETE", f"/controller/network/{network_id}")

    def get_network(self, network_id):
        return self._request("GET", f"/controller/network/{network_id}")

    def list_members(self, network_id):
        return self._request("GET", f"/controller/network/{network_id}/member") or {}

    def get_member(self, network_id, member_id):
        return self._request("GET", f"/controller/network/{network_id}/member/{member_id}")

    def set_member(self, network_id, member_id, data):
        return self._request("POST", f"/controller/network/{network_id}/member/{member_id}", data)

    def delete_member(self, network_id, member_id):
        return self._request("DELETE", f"/controller/network/{network_id}/member/{member_id}")

    def member_online(self, member_id):
        """Online iff GET /peer/<addr> returns at least one path (R3, V11)."""
        peer = self._request("GET", f"/peer/{member_id}") or {}
        paths = peer.get("paths")
        return bool(paths)
