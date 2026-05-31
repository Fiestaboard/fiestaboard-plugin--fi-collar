# Fi Collar Plugin

Display step count and sleep stats from a Fi Smart Dog Collar on your FiestaBoard.

![Fi Collar Display](./docs/board-display.png)

**→ [Setup Guide](./docs/SETUP.md)**

## Overview

The Fi Collar plugin fetches today's activity and rest stats for your dog from the Fi mobile app's backend (api.tryfi.com). Steps, step goal, distance, sleep, and nap time are all pulled in a single refresh.

Fi does not publish a public API — this plugin uses the same unofficial GraphQL endpoint as the [hass-tryfi](https://github.com/sbabcock23/hass-tryfi) Home Assistant integration and its underlying [pytryfi](https://github.com/sbabcock23/pytryfi) library. Expect occasional breakage when Fi updates their app.

## Template Variables

| Variable | Description | Example |
|---|---|---|
| `fi_collar.pet_name` | The pet's name | `Daisy` |
| `fi_collar.steps` | Today's step count | `8421` |
| `fi_collar.step_goal` | Today's step goal | `10000` |
| `fi_collar.steps_pct` | Percent of step goal achieved | `84%` |
| `fi_collar.distance_m` | Today's distance in meters | `4231` |
| `fi_collar.sleep_hours` | Time spent sleeping today | `8h 12m` |
| `fi_collar.nap_hours` | Time spent napping today | `1h 45m` |
| `fi_collar.total_rest_hours` | Sleep + nap today | `9h 57m` |

## Example Template

```
{{fi_collar.pet_name|upper}} TODAY

STEPS  {{fi_collar.steps}}
GOAL   {{fi_collar.steps_pct}}
SLEEP  {{fi_collar.sleep_hours}}
```

## Configuration

| Setting | Name | Description | Required |
|---|---|---|---|
| `email` | Fi Account Email | Email for your Fi account | Yes |
| `password` | Fi Account Password | Password for your Fi account | Yes |
| `pet_name` | Pet Name | Pet to track; defaults to the first pet on the account | No |
| `refresh_seconds` | Refresh Interval | Default 600s. Don't poll faster than once per minute. | No |

Credentials may also be supplied via `FI_EMAIL` / `FI_PASSWORD` env vars.

## Caveats

- **Unofficial API.** Fi can change the backend at any time. If you start seeing errors, check upstream pytryfi for changes.
- **Don't poll aggressively.** Once every 5–10 minutes is plenty; Fi has been known to throttle or log out misbehaving clients.
- **Credentials are sent to api.tryfi.com.** Same as logging into the Fi mobile app.

## Author

FiestaBoard Team
