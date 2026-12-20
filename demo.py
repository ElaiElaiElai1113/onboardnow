"""Load fictional agency examples through the two real APIs."""

import time
from datetime import date, timedelta

import httpx

agency = httpx.Client(
    base_url="http://127.0.0.1:8260/api/",
    headers={"X-Onboard": "local"},
    trust_env=False,
)
client = httpx.Client(
    base_url="http://127.0.0.1:8261/api/",
    headers={"X-Onboard": "local"},
    trust_env=False,
)


def post(path, **args):
    return (
        (client if path.startswith("portal") else agency)
        .post(path, **args)
        .raise_for_status()
        .json()
    )


def read():
    return agency.get("dashboard").raise_for_status().json()


def wait(id, phase):
    for _ in range(180):
        d = read()
        p = next(p for p in d["projects"] if p["id"] == id)
        if any(j["state"] == "failed" and j["project"] == id for j in d["jobs"]):
            raise RuntimeError(id)
        if p["phase"] == phase and all(
            j["state"] == "done" for j in d["jobs"] if j["project"] == id
        ):
            return p
        time.sleep(0.6)
    raise TimeoutError(id)


examples = [
    (
        "Fern Supply",
        "commerce",
        "Ready",
        "Open a low-waste home supply store",
        "Eco-conscious families",
    ),
    (
        "Cove Goods",
        "growth",
        "Active",
        "Drive interest in a coastal home collection",
        "First-time homeowners",
    ),
    (
        "Form & Fold",
        "brand",
        "Ready",
        "Design a visual identity for our print shop",
        "Independent designers",
    ),
    ("Moss House", "web", "Intake", "", ""),
    (
        "Daybreak",
        "growth",
        "Active",
        "Grow signups for a morning yoga class",
        "Remote workers in Manila",
    ),
    (
        "Alto Studio",
        "web",
        "Review",
        "Build a portfolio to win design commissions",
        "Boutique hotel owners",
    ),
    (
        "Luna Skin",
        "brand",
        "Active",
        "Refresh our skincare packaging",
        "Customers with sensitive skin",
    ),
    ("Field Notes", "web", "Intake", "", ""),
    (
        "Orbit Coffee",
        "commerce",
        "Review",
        "Launch a subscription store for single-origin coffee",
        "Home brewers in the Philippines",
    ),
]


def seed():
    for i, (name, template, state, goal, audience) in enumerate(examples):
        id = "forma-sample-" + str(i)
        print(name, flush=True)
        if any(p["id"] == id for p in read()["projects"]):
            continue
        post(
            "projects",
            json={
                "name": name,
                "contact": ["Eli Tan", "Ivy Yu", "Ari Kim"][i % 3],
                "email": "hello" + str(i) + "@example.com",
                "agency": "Forma Studio",
                "owner": read()["owners"][i % 3],
                "template": template,
                "start": str(date.today() + timedelta(days=i - 4)),
                "nonce": id,
            },
        )
        if state == "Intake":
            continue
        url = "portal/" + wait(id, "Intake")["token"]
        path = "projects/" + id
        post(url, json={"goal": goal, "audience": audience})
        p = wait(id, "Review")
        print(p["brief"], flush=True)
        if state == "Review":
            continue
        post(
            path,
            json={
                "action": "approve",
                "brief": p["brief"]["text"],
                "welcome": p["welcome"],
            },
        )
        p = wait(id, "Active")
        post(
            url + "/files",
            files={
                "file": (
                    "Brand guide.txt",
                    name + " | Natural light, high contrast, simple typography.",
                )
            },
        )
        for k in list(p["access"])[: None if state == "Ready" else 1]:
            post(url + "/access", params={"item": k})
            post(path, json={"action": "verify", "item": k})
        for k in range(len(p["tasks"]) if state == "Ready" else i % 3):
            post(path, json={"action": "task", "item": str(k)})
        wait(id, "Active")
        if state == "Ready":
            post(path, json={"action": "finish"})
            wait(id, "Ready")


if __name__ == "__main__":
    seed()
