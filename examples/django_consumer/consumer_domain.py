"""A tiny consumer-owned domain composed only through CleanForce public APIs."""

from __future__ import annotations

from backend_platform.api import define_http_endpoint, forbidden
from django.http import HttpRequest
from ninja import Router, Schema


class ConsumerItem(Schema):
    item_id: str
    label: str


def read_consumer_item(request: HttpRequest, item_id: str) -> ConsumerItem:
    if request.headers.get("X-Consumer-Access") != "allow":
        raise forbidden("Consumer policy denied this operation.")
    return ConsumerItem(item_id=item_id, label="Consumer-owned example")


router = Router(tags=["consumer-example"])
define_http_endpoint(
    router,
    method="get",
    path="/consumer/items/{item_id}",
    endpoint=read_consumer_item,
    response=ConsumerItem,
)
