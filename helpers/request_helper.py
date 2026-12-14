from flask import request


def get_request_data():

    if request.is_json:
        return request.get_json(silent=True)

    return request.form.to_dict()