# Fi Collar Setup Guide

Display step count and sleep stats from a Fi Smart Dog Collar.

## Overview

The Fi Collar plugin signs in to your Fi account at api.tryfi.com (the same backend the Fi mobile app uses) and pulls today's activity and rest summary for one of your pets.

- Upstream reference: https://github.com/sbabcock23/pytryfi
- Home Assistant analog: https://github.com/sbabcock23/hass-tryfi

### Prerequisites

- A Fi account (email + password) with at least one active collar paired to a pet.
- No API key — Fi does not offer one. This plugin uses the unofficial mobile-app API.

## Quick Setup

1. **Enable** — Go to **Integrations** in your FiestaBoard settings and enable **Fi Collar**.
2. **Configure** — Enter your Fi account email and password. Optionally specify a pet name if you have more than one pet.
3. **Template** — Add a page using the `fi_collar` plugin variables:
   ```
   {{fi_collar.pet_name|upper}} TODAY

   STEPS  {{fi_collar.steps}}
   GOAL   {{fi_collar.steps_pct}}
   SLEEP  {{fi_collar.sleep_hours}}
   ```
4. **View** — Navigate to your board page to see the live display.

## Configuration Reference

| Setting | Name | Description | Default |
|---|---|---|---|
| `enabled` | Enabled | | `False` |
| `email` | Fi Account Email | Email for your Fi account | — |
| `password` | Fi Account Password | Password for your Fi account | — |
| `pet_name` | Pet Name | Pet to track (case-insensitive). If omitted, the first pet on the account is used. | — |
| `refresh_seconds` | Refresh Interval (seconds) | How often to refresh stats. Minimum 300. | `600` |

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

## Troubleshooting

- **HTTP 401 / 403** — credentials rejected, or your session was invalidated. Re-enter password.
- **"No Fi pets found"** — make sure your account has at least one pet with a paired, active collar. If you have multiple pets, set `pet_name` to disambiguate.
- **`sleep_hours` reports `0h`** — Fi occasionally returns no sleep data for fresh days or just after charging the collar. Should populate within an hour or two.
- **Suddenly broken across the board** — Fi may have changed their API. Check the [pytryfi issues](https://github.com/sbabcock23/pytryfi/issues) for upstream reports.
- **Rate limiting** — keep `refresh_seconds` at 300+ to avoid being throttled or logged out.
