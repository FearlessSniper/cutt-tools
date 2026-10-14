# Usage
1. Get your timetable data at [https://campusapps.itsc.cuhk.edu.hk/store/chkadfs/login_adfs_stt.aspx?appid=classtt](https://campusapps.itsc.cuhk.edu.hk/store/chkadfs/login_adfs_stt.aspx?appid=classtt).
2. Convert the downloaded timetable JSON to an iCalendar file:

	```bash
	cutt ics login_adfs_stt.json
	```

	This writes `login_adfs_stt.ics` by default. Use `-o` or `--output` to choose a different destination:

	```bash
	cutt ics login_adfs_stt.json --output timetable.ics
	```