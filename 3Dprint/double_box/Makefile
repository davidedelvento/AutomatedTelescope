all: box.py
	python3 $?
	mv box.stl ~
	mv lid.stl ~

test: box.py
	python3 $? --test
	mv test_eth_usb.stl ~
	mv test_rj12.stl ~
	mv test_usbc_hdmi.stl ~
