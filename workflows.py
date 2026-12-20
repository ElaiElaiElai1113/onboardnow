"""Regenerate the standalone n8n imports for the demo."""

import json
import uuid
from pathlib import Path

flows = {
    "plan": [
        (
            "Check intake",
            """if(!d.name || !d.goal || !d.plan.tasks.length) throw Error("Incomplete intake");
return { ...d, folders: ['01 Brief', '02 Client files', '03 Delivery'] };""",
        ),
        (
            "Set milestones",
            """const tasks=d.plan.tasks.map((title,i)=>({title, days:1+i*2}));
return {...d,tasks};""",
        ),
        (
            "Write welcome",
            """return {folders:d.folders, tasks:d.tasks,
welcome:d.template==='movein'?'Hi '+d.contact+',\\n\\nWe have your move-in plans. Please check your portal for lease and key collection details.\\n\\n'+d.owner:'Hi '+d.contact.split(' ')[0]+',\\n\\nWelcome to '+d.agency+'! We received the brief for '+d.name+'. Your first milestone is '+d.tasks[0].title.toLowerCase()+'. Please check the access requests and files in your portal. Never send passwords.\\n\\n'+d.owner};""",
        ),
    ],
    "reminder": [
        (
            "Check outstanding items",
            """return {...d, items:d.pending.filter(Boolean)};""",
        ),
        (
            "Prepare reminder",
            """return {send:d.items.length>0, body:'Hi '+d.contact.split(' ')[0]+',\\n\\nWe are waiting on these items for '+d.name+':\\n• '+d.items.join('\\n• ')+'\\n\\nPlease use the portal to update us. Do not share passwords.'};""",
        ),
    ],
    "handoff": [
        (
            "Check completion",
            """if(d.pending.length || d.tasks.some(t=>!t.done)) throw Error("Onboarding incomplete"); return d;""",
        ),
        (
            "Notify project team",
            """return {body:d.name+(d.template==='movein'?' is ready for move-in. ':' is ready for kickoff. ')+d.owner+' completed '+d.tasks.length+' milestones. The project files and brief are in the client folder.'};""",
        ),
    ],
}
for key, steps in flows.items():
    ident = "OnboardNow" + key.title()

    def uid(name, ident=ident):
        return str(uuid.uuid5(uuid.NAMESPACE_OID, ident + name))

    nodes = [
        {
            "id": uid("start"),
            "name": "Receive event",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2,
            "webhookId": uid("hook"),
            "position": [0, 0],
            "parameters": {
                "httpMethod": "POST",
                "path": "onboardnow-" + key,
                "responseMode": "lastNode",
                "responseData": "firstEntryJson",
                "options": {},
            },
        }
    ]
    connections = {}
    for i, (name, code) in enumerate(steps, 1):
        getter = "$input.first().json" + (".body" if i == 1 else "")
        js = "const {event,data:d}=" + getter + ";\n"
        js += (
            "const data=(()=>{"
            + code
            + "})();\nreturn [{json:{event,data,execution:String($execution.id)}}];"
        )
        connections[nodes[-1]["name"]] = {
            "main": [[{"node": name, "type": "main", "index": 0}]]
        }
        nodes.append(
            {
                "id": uid(name),
                "name": name,
                "type": "n8n-nodes-base.code",
                "typeVersion": 2,
                "position": [270 * i, 0],
                "parameters": {"jsCode": js},
            }
        )
    workflow = {
        "id": ident,
        "name": "OnboardNow · " + key.title(),
        "active": False,
        "nodes": nodes,
        "connections": connections,
        "settings": {"executionOrder": "v1"},
    }
    Path("workflows", ident + ".json").write_text(
        json.dumps(workflow, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
