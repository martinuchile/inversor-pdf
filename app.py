import streamlit as st
import fitz  # PyMuPDF
import numpy as np

def optimizar_notas(pdf_bytes, umbral_brillo=100, resolucion=4.0):
    # Leemos el PDF desde los bytes que sube el usuario
    doc_original = fitz.open(stream=pdf_bytes, filetype="pdf")
    doc_nuevo = fitz.open()

    for num_pagina in range(len(doc_original)):
        pagina = doc_original.load_page(num_pagina)
        matriz = fitz.Matrix(resolucion, resolucion)
        pix = pagina.get_pixmap(matrix=matriz)

        centro_x, centro_y = int(pix.width / 2), int(pix.height / 2)
        color_fondo = pix.pixel(centro_x, centro_y)
        brillo_promedio = sum(color_fondo[:3]) / 3

        if brillo_promedio < umbral_brillo:
            n_canales = pix.n
            img_original = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, n_canales)
            img_invertida = img_original.copy()
            
            img_invertida[:, :, :3] = 255 - img_original[:, :, :3]
            
            gris_claro = (img_invertida[:, :, 0] > 200) & \
                         (img_invertida[:, :, 1] > 200) & \
                         (img_invertida[:, :, 2] > 200)
            img_invertida[gris_claro, :3] = [255, 255, 255]

            tinta_oscura = (img_invertida[:, :, 0] < 150) & \
                           (img_invertida[:, :, 1] < 150) & \
                           (img_invertida[:, :, 2] < 150)
            img_invertida[tinta_oscura, :3] = [0, 0, 0]
            
            for img_info in pagina.get_image_info():
                bbox = img_info["bbox"]
                rect = fitz.Rect(bbox) * matriz
                
                x0, y0 = max(0, int(rect.x0)), max(0, int(rect.y0))
                x1, y1 = min(pix.width, int(rect.x1)), min(pix.height, int(rect.y1))
                
                if x1 > x0 and y1 > y0:
                    img_invertida[y0:y1, x0:x1] = img_original[y0:y1, x0:x1]
            
            pix_final = fitz.Pixmap(fitz.csRGB if n_canales in (3, 4) else fitz.csGRAY, 
                                    pix.width, pix.height, 
                                    img_invertida.tobytes(), 
                                    pix.alpha)
            
            nueva_pagina = doc_nuevo.new_page(width=pagina.rect.width, height=pagina.rect.height)
            nueva_pagina.insert_image(nueva_pagina.rect, pixmap=pix_final)
            
        else:
            nueva_pagina = doc_nuevo.new_page(width=pagina.rect.width, height=pagina.rect.height)
            nueva_pagina.insert_image(nueva_pagina.rect, pixmap=pix)

    # En vez de guardar en disco, exportamos a bytes
    pdf_salida_bytes = doc_nuevo.tobytes()
    doc_nuevo.close()
    doc_original.close()
    
    return pdf_salida_bytes

# --- INTERFAZ DE STREAMLIT ---
st.set_page_config(page_title="Inversor GoodNotes", page_icon="📝")

st.title("Inversor de GoodNotes 📝➡️🖨️")
st.write("Sube tus apuntes con fondo oscuro. La app detectará automáticamente si la hoja es negra, la invertirá a blanco puro y mejorará la tinta para que no gastes de más al imprimir.")

archivo_subido = st.file_uploader("Sube tu PDF aquí", type="pdf")

if archivo_subido is not None:
    if st.button("Optimizar PDF"):
        with st.spinner("Procesando las páginas a alta resolución... (puede tardar unos segundos)"):
            try:
                # Leemos el archivo subido
                pdf_bytes = archivo_subido.read()
                
                # Ejecutamos nuestra magia
                pdf_listo = optimizar_notas(pdf_bytes)
                
                st.success("¡Documento procesado con éxito!")
                
                # Botón de descarga
                st.download_button(
                    label="⬇️ Descargar PDF Listo para Imprimir",
                    data=pdf_listo,
                    file_name=f"imprimir_{archivo_subido.name}",
                    mime="application/pdf"
                )
            except Exception as e:
                st.error(f"Ocurrió un error al procesar: {e}")
