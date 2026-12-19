set -eu
if [ "$SENSOR_PROFILE" = absent ]; then
 config="$(find "$HOME/.android/" -iname config.ini | grep 'qa_qibla.avd' | head -1)"
 test -f "$config"
 sed -i -E '/^hw\.(accelerometer|gyroscope|sensors\.(magnetic_field|orientation))[ ]*=/d' "$config"
 printf '\nhw.accelerometer=no\nhw.gyroscope=no\nhw.sensors.magnetic_field=no\nhw.sensors.orientation=no\n' >> "$config"
 grep '^hw\.' "$config" | grep -E 'magnetic_field|accelerometer|orientation|gyroscope'
fi
