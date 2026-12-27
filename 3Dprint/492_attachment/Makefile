all: bracket.py
	python3 $?
	mv bracket.stl ~
	mv C-plate.stl ~

test: bracket.py
	python3 $? --test
	mv bracket.stl ~
	mv C-plate.stl ~
