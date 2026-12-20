from threading import Event, Thread

import uvicorn

from backend import db, jobs, main


def server(app, port):
    return uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False)
    )


if __name__ == "__main__":
    db.setup()
    main.defaults()
    stop = Event()
    portal = server(main.portal, 8261)
    Thread(target=portal.run, daemon=True).start()
    runner = Thread(target=jobs.worker, args=(stop,), daemon=True)
    runner.start()
    try:
        server(main.admin, 8260).run()
    finally:
        portal.should_exit = True
        stop.set()
        runner.join(5)
