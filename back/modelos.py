"""Peça: BACK. Lista dos modelos do Whisper: de onde vêm e como conferir cada arquivo."""

# Cada arquivo tem o tamanho em bytes e uma impressão digital (SHA-256).
# Se o que foi baixado não bater com ela, o arquivo é descartado.
MODELOS = {
    "base": {
        "endereco": "Systran/faster-whisper-base",
        "versao": "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
        "arquivos": {
            "config.json": (
                2309,
                "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a",
            ),
            "model.bin": (
                145217532,
                "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
            ),
            "tokenizer.json": (
                2203239,
                "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
            ),
            "vocabulary.txt": (
                459861,
                "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
            ),
        },
    },
    "small": {
        "endereco": "Systran/faster-whisper-small",
        "versao": "536b0662742c02347bc0e980a01041f333bce120",
        "arquivos": {
            "config.json": (
                2370,
                "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
            ),
            "model.bin": (
                483546902,
                "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
            ),
            "tokenizer.json": (
                2203239,
                "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
            ),
            "vocabulary.txt": (
                459861,
                "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
            ),
        },
    },
    "medium": {
        "endereco": "Systran/faster-whisper-medium",
        "versao": "08e178d48790749d25932bbc082711ddcfdfbc4f",
        "arquivos": {
            "config.json": (
                2257,
                "3622a2ddc41ec0e0fd4e68c13c6830f03b90c38d89aaad184de02c8c642cf807",
            ),
            "model.bin": (
                1527906378,
                "9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae",
            ),
            "tokenizer.json": (
                2203239,
                "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
            ),
            "vocabulary.txt": (
                459861,
                "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
            ),
        },
    },
    "turbo": {
        "endereco": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
        "versao": "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
        "arquivos": {
            "config.json": (
                2263,
                "b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e",
            ),
            "model.bin": (
                1617884929,
                "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da",
            ),
            "preprocessor_config.json": (
                340,
                "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711",
            ),
            "tokenizer.json": (
                2710337,
                "297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd",
            ),
            "vocabulary.json": (
                1068114,
                "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1",
            ),
        },
    },
}

# O que o usuário escolhe na tela e o modelo usado em cada opção.
# O 'small' já é baixado pelo instalador; 'base' e 'medium' ficaram só para comparação.
QUALIDADES = {"rapida": "small", "melhor": "turbo"}
