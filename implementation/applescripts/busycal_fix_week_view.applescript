-- BusyCal opens on the Google calendar with a 3-day week and the Fruux group
-- collapsed. Re-apply "Week view shows the next: 5 days" FIRST (changing it resets
-- the selected calendar), then expand Fruux so the macro can click the calendar.
-- Runs inside Keyboard Maestro (which holds the Accessibility permission).
property calName : "work lessons iAt"
property daysWanted : "5 days"
property nudgeDays : "4 days"

tell application "BusyCal" to activate
delay 0.8
tell application "System Events"
	tell process "BusyCal"
		-- 1. Settings > General: set 4 days then 5 days (re-picking 5 alone may not apply)
		click (first menu item of menu 1 of menu bar item "BusyCal" of menu bar 1 whose name starts with "Settings")
		set sw to missing value
		repeat 20 times
			try
				set sw to first window whose name is "General"
				exit repeat
			end try
			delay 0.5
		end repeat
		if sw is missing value then error "BusyCal Settings window did not open"
		set pb to pop up button 3 of sw -- "Week view shows the next:"
		repeat with choice in {nudgeDays, daysWanted}
			click pb
			delay 0.3
			click menu item (contents of choice) of menu 1 of pb
			delay 0.5
		end repeat
		-- close Settings through its red button (⌘W could hit the calendar window)
		click (first button of sw whose subrole is "AXCloseButton")
		delay 1

		-- 2. expand Fruux (collapsed at launch) until the calendar row is visible
		set found to false
		repeat 25 times
			try
				set ol to outline 1 of scroll area 1 of splitter group 1 of splitter group 1 of window 1
				set target to missing value
				repeat with r in rows of ol
					try
						if (my rowLabel(r)) is calName then set target to r
					end try
				end repeat
				if target is not missing value then
					-- Fruux is expanded and the calendar row is visible: done. The macro then
					-- control-clicks the row with Click at Found Image and chooses
					-- "Show only this calendar" (first menu item): the menu is not exposed to scripting.
					set found to true
					exit repeat
				else
					-- Fruux is the first sidebar row (its label is not exposed): a real click expands it
					set grp to row 1 of ol
					set gp to position of grp
					set gs to size of grp
					click at {(item 1 of gp) + 60, (item 2 of gp) + ((item 2 of gs) / 2)}
					delay 1.2
				end if
			end try
			delay 1.5
		end repeat
		if not found then error "BusyCal sidebar row '" & calName & "' not found"

	end tell
end tell

-- calendar rows hold a text field, group header rows a static text
on rowLabel(r)
	tell application "System Events"
		try
			return (value of text field 1 of UI element 1 of r) as text
		end try
		try
			return (value of static text 1 of UI element 1 of r) as text
		end try
		try
			return (name of UI element 1 of r) as text
		end try
	end tell
	return ""
end rowLabel
