#!/bin/sh
# SparkyFitness house standard for new people (Jason 12-17: "I setup some things like oz and lbs ... when others join
# they won't need that"; then "miles, and for me everyone but robin lee and my sister it's pacific time").
# The app writes every preference itself when an account is made, so a column default would never apply. This runs
# every 5 min (cron): each account seen for the first time whose units are still the app's own defaults
# (kg / cm / ml) gets the house units, ONCE; then it is listed in ~/sparky/standardized.txt and never touched again,
# so a person's own later changes stand.
# House standard: lbs, ft_in, miles, oz, kcal, MM/dd/yyyy, h:mm A, timezone America/Los_Angeles -- except Robin Lee and
# Casey (Jason's sister), whose timezone is left to the app (their browser).
# Casey is skipped entirely (Jason 12-17: military + nurse: metric, and the app's own first-login setup asks her).
STATE=/home/user/sparky/standardized.txt
NO_TZ='guest-robin-lee-|kopoboi85@|guest-casey-'
touch "$STATE"
Q() { docker exec sparkyfitness-db psql -U sparky -d sparkyfitness_db -tAc "$1"; }
Q "select p.user_id || '|' || coalesce(u.email,'') from user_preferences p left join \"user\" u on u.id = p.user_id" |
while IFS='|' read -r id email; do
  [ -n "$id" ] || continue
  grep -qx "$id" "$STATE" && continue
  if echo "$email" | grep -q 'guest-casey-'; then echo "$id" >> "$STATE"; echo "$(date '+%F %T') $id skipped (Casey: metric)"; continue; fi
  tz=", timezone='America/Los_Angeles'"
  echo "$email" | grep -qE "$NO_TZ" && tz=""
  n=$(Q "update user_preferences set default_weight_unit='lbs', default_measurement_unit='ft_in', default_distance_unit='miles', water_display_unit='oz', energy_unit='kcal', date_format='MM/dd/yyyy', time_format='h:mm A'$tz, updated_at=now() where user_id='$id' and default_weight_unit='kg' and default_measurement_unit='cm' and water_display_unit='ml' returning 1" | grep -c 1)
  echo "$id" >> "$STATE"
  echo "$(date '+%F %T') $id standardized=$n tz=${tz:+pacific}"
done
# Everyone new (Casey too; Jason 12-17: "coaches be started on new sign on ... They can adjust the settings"):
# the 8 built-in coaches ON (copied from Jason's built-in rows; never his own custom coaches), a coach profile with the
# app defaults, and the house AI picked (chat = Groq large, free tier, while the PC GPU is jammed; vision = Claude for food photos). Once per
# person: ~/sparky/coached.txt. A person's own later changes stand.
CSTATE=/home/user/sparky/coached.txt
touch "$CSTATE"
OWNER="(select id from \"user\" where email='user1@example.com')"
Q "select id from \"user\"" | while read -r id; do
  [ -n "$id" ] || continue
  grep -qx "$id" "$CSTATE" && continue
  Q "insert into user_coaches (user_id, builtin_key, tool_categories, sort_order, enabled, rules, settings, mode)
     select '$id', builtin_key, tool_categories, sort_order, true, rules, settings, mode from user_coaches
     where user_id=$OWNER and builtin_key is not null and '$id' <> $OWNER
     on conflict (user_id, builtin_key) where builtin_key is not null do nothing" >/dev/null
  Q "insert into coach_profile (user_id) values ('$id') on conflict (user_id) do nothing" >/dev/null
  Q "update user_preferences set
       active_ai_service_id = coalesce(active_ai_service_id, (select id from ai_service_settings where is_public and service_name='Groq (large)')),
       active_vision_ai_service_id = coalesce(active_vision_ai_service_id, (select id from ai_service_settings where is_public and service_name='Claude vision'))
     where user_id='$id'" >/dev/null
  echo "$id" >> "$CSTATE"
  echo "$(date '+%F %T') $id coaches on, house AI set"
done
