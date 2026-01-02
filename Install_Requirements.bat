@echo off
color 87
echo  -------------------------
echo.                    
echo         Welcome!         
echo      press enter to       
echo    install requirements   
echo.
echo  -------------------------
pause > nul
pip install -r requirements.txt
echo.
echo Done! You can now review the install proccess.
echo Press enter to exit.
echo.
pause > nul