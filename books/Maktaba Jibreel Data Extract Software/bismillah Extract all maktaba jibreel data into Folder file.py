import sqlite3
import os
PYTHONUTF8 = 1
for i in enumerate(range(6000)):
	if(os.path.exists("../"+str(i[0])+".mjbz")):
		db = "../"+str(i[0])+".mjbz"
		con = sqlite3.connect(db)
		cursor = con.cursor()
		data = cursor.execute("SELECT *  from Title").fetchall()
		Nbook = cursor.execute("SELECT * FROM Information").fetchall()[7][1]+".html".replace("/"," ").replace("\\"," ").replace("\/"," ")
		cat = cursor.execute("SELECT Name FROM Category ORDER BY P_MJCN").fetchall()
		categ = "";
		for catN in cat:
				categ += str(catN[0])+"/"
		file = cursor.execute("SELECT *  from Information").fetchall()[11][1]
		if file.strip() == "" or re.search(".",categ) == None:
			pass
		else:
			try:
				if(os.path.exists(categ)==False):
					os.makedirs(categ)
			except:
					if(os.path.exists("yaAllah")==False):
						os.makedirs("yaAllah")
					categ = "yaAllah/"
			try:
				a = open(categ+Nbook,"w",encoding="utf-8")
				for line in data:
					#Reference
					#toFile = "<a href=\"../PDF/"+str(file)+"#page="+str(line[2]).replace("\n","").replace("\r","")+"\">"+str(line[1]).replace("\n","").replace("\r","")+" :: "+Namebk.replace("\n","").replace("\r","")+" صفحہ: "+str(line[2]).replace("\n","").replace("\r","")+"</a>\n"
					#End
					toFile = "<a href=\"../PDF/"+str(file)+"#page="+str(line[2]).replace("\n","").replace("\r","")+"\">"+str(line[1]).replace("\n","").replace("\r","")+"</a>\n"
					if toFile == "":
						pass
					else:
						a.write(str(toFile))
				a.close();
			except:
				a = open("error.txt","a",encoding="utf-8")
				a.write(categ+Nbook)