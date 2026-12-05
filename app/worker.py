"""RabbitMQ consumer: python -m app.worker"""
import json, os, pika
from pydantic import ValidationError
from .database import SessionLocal
from .schemas import EventCreate
from .services import ingest_event


def main():
    url = os.getenv('RABBITMQ_URL')
    if not url:
        raise RuntimeError('Set RABBITMQ_URL before starting the worker')
    connection = pika.BlockingConnection(pika.URLParameters(url))
    channel = connection.channel()
    queue = 'payshield.payment_events'
    channel.queue_declare(queue=queue, durable=True)
    channel.basic_qos(prefetch_count=1)

    def handle(ch, method, properties, body):
        db = SessionLocal()
        try:
            event = EventCreate.model_validate_json(body)
            ingest_event(db, event)
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except (ValidationError, ValueError) as exc:
            print(f'Rejected invalid event: {exc}')
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        except Exception as exc:
            db.rollback()
            print(f'Transient processing error: {exc}')
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        finally:
            db.close()

    channel.basic_consume(queue=queue, on_message_callback=handle)
    print('PayShield event worker listening...')
    channel.start_consuming()

if __name__ == '__main__':
    main()
