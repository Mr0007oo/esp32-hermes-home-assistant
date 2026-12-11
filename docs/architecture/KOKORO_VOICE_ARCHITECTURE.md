# Kokoro Voice Architecture

Official pipeline codes are `a,b,e,f,h,i,p,j,z`. The selected model revision is validated against the official Kokoro voice metadata before an ID is configured. French has one official female voice and no verified male voice.

The service uses one shared ONNX model instance, lazy synthesis, cached loaded voices, bounded request timeouts and a strict same-language registry. Cross-language fallback is forbidden.
