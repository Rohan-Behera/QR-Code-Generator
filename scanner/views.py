from io import BytesIO
from pathlib import Path
from PIL import Image
from django.conf import settings
from django.shortcuts import render
import qrcode
from django.core.files.storage import FileSystemStorage
from django.core.files.base import ContentFile
from scanner.models import QRCode
from pyzbar.pyzbar import decode

# Create your views here.
def generate_qr(request):
    qr_image_url = None
    if request.method == 'POST':
        mobile_number = request.POST.get('mobile_number')
        data = request.POST.get('qr_data')

        if not mobile_number or not len(mobile_number) or not mobile_number.isdigit():
            return render(request,'scanner/generate.html',{'error': 'Please enter a valid mobile number'})
        
        #Generate the QR code image
        qr_code = f"{data}|{mobile_number}"
        qr = qrcode.make(qr_code)
        qr_img_io = BytesIO() # creates a Byte stream object
        # save the QR code image to the byte stream object
        qr.save(qr_img_io, format='PNG')
        qr_img_io.seek(0) # reset the postion of the stream to the beginning 

        # define the storage path of the image
        qr_image_path = settings.MEDIA_ROOT / 'qr_codes'
        fs = FileSystemStorage(location = qr_image_path, base_url = '/media/qr_codes/')
        filename = f"{data}_{mobile_number}.png"
        qr_img_content = ContentFile(qr_img_io.read(), name=filename)
        file_path = fs.save(filename, qr_img_content)
        qr_image_url = fs.url(filename)

        #save the QR code data and mobile number to the database
        QRCode.objects.create(data=data, mobile_number=mobile_number)
    return render(request,'scanner/generate.html', {'qr_image_url' : qr_image_url})

def scan_qr(request):
    result = None
    if request.method == 'POST' and request.FILES.get('qr_image'):
       mobile_number = request.POST.get('mobile_number')
       qr_image = request.FILES['qr_image']

       if not mobile_number or not len(mobile_number) or not mobile_number.isdigit():
           return render(request,'scanner/scanner.html',{'error': 'Please enter a valid mobile number'})

       fs = FileSystemStorage()
       filename = fs.save(qr_image.name, qr_image)        
       image_path = Path(fs.location) / filename 

       try:
           image = Image.open(image_path)
           decoded_image = decode(image)

           if decoded_image:
               # get the decoded data from the first index of the decoded object
               qr_content = decoded_image[0].data.decode('utf-8').strip()
               qr_data, qr_mobile_number = qr_content.split('|')

               # check if the mobile number from the form matches the one in the QR code
               qr_entry = QRCode.objects.filter(data=qr_data, mobile_number=qr_mobile_number).first()
               if qr_entry and qr_mobile_number == mobile_number:
                   result = "QR code is valid and matches the mobile number."

                   # Optionally, you can delete the qr entr from db
                   qr_entry.delete()
                   
                   # Optionally, delete the uploaded image after processing
                   image_url_path = settings.MEDIA_ROOT / 'qr_codes'/ f"{qr_data}_{qr_mobile_number}.png"
                   if image_url_path.exists():
                       image_url_path.unlink() # delete the file

                    #delete the uploaded image after processing
                   if image_path.exists():
                       image_path.unlink() # delete the file
               else:
                     result = "QR code is invalid or does not match the mobile number."
           else:
                result = "No QR code found in the image."
       except Exception as e:
           result = f"Error processing the image: {str(e)}"
       finally:
            # Ensure the uploaded image is deleted after processing
            if image_path.exists():
                image_path.unlink()
            
    
    return render(request,'scanner/scanner.html',{'result' : result})