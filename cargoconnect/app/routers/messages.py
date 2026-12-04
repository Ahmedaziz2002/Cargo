from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, aliased

from app.database.connection import get_db
from app.database.models import (
    Consignment,
    Message,
    Notification,
    SupportChatMessage,
    User,
)
from app.schemas.message import (
    AdminMessageResponse,
    MessageCreate,
    MessageResponse,
    SupportAnswer,
    SupportChatMessageResponse,
    SupportQuestion,
)
from app.services.auth_service import get_admin_user, get_current_user
from app.services.support_service import answer_support_question

router = APIRouter(tags=["support and messaging"])
admin_api = APIRouter(prefix="/api/admin", tags=["admin support"])


def get_customer_consignment(
    consignment_id: int, customer: User, db: Session
) -> Consignment:
    consignment = db.scalar(
        select(Consignment).where(
            Consignment.id == consignment_id,
            Consignment.customer_id == customer.id,
        )
    )
    if not consignment:
        raise HTTPException(status_code=404, detail="Consignment not found.")
    return consignment


def primary_admin(db: Session) -> User:
    admin = db.scalar(select(User).where(User.role == "admin").order_by(User.id).limit(1))
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Customer support is not configured. Please try again later.",
        )
    return admin


def send_customer_message(
    *,
    customer: User,
    consignment: Consignment,
    content: str,
    db: Session,
) -> Message:
    admin = primary_admin(db)
    message = Message(
        consignment_id=consignment.id,
        sender_id=customer.id,
        recipient_id=admin.id,
        message=content,
    )
    db.add(message)
    db.add(
        Notification(
            user_id=admin.id,
            consignment_id=consignment.id,
            title="New customer support message",
            message=f"{customer.full_name} sent a message about {consignment.tracking_number}.",
        )
    )
    db.flush()
    return message


def save_assistant_turn(
    *,
    customer: User,
    consignment: Consignment | None,
    question: str,
    answer: str,
    db: Session,
) -> None:
    consignment_id = consignment.id if consignment else None
    db.add_all(
        [
            SupportChatMessage(
                user_id=customer.id,
                consignment_id=consignment_id,
                sender_role="customer",
                message=question,
            ),
            SupportChatMessage(
                user_id=customer.id,
                consignment_id=consignment_id,
                sender_role="assistant",
                message=answer,
            ),
        ]
    )


@router.get(
    "/api/support/assistant/history",
    response_model=list[SupportChatMessageResponse],
)
def get_assistant_history(
    request: Request,
    consignment_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    customer = get_current_user(request, db)
    if customer.role != "customer":
        raise HTTPException(status_code=403, detail="Customer access is required.")

    query = select(SupportChatMessage).where(
        SupportChatMessage.user_id == customer.id
    )
    if consignment_id is None:
        query = query.where(SupportChatMessage.consignment_id.is_(None))
    else:
        get_customer_consignment(consignment_id, customer, db)
        query = query.where(
            or_(
                SupportChatMessage.consignment_id == consignment_id,
                SupportChatMessage.consignment_id.is_(None),
            )
        )
    return db.scalars(
        query.order_by(SupportChatMessage.created_at.asc(), SupportChatMessage.id.asc())
    ).all()


@router.get(
    "/api/consignments/{consignment_id}/messages",
    response_model=list[MessageResponse],
)
def get_customer_messages(
    consignment_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    customer = get_current_user(request, db)
    if customer.role != "customer":
        raise HTTPException(status_code=403, detail="Customer access is required.")
    consignment = get_customer_consignment(consignment_id, customer, db)
    messages = db.scalars(
        select(Message)
        .where(Message.consignment_id == consignment.id)
        .order_by(Message.created_at.asc(), Message.id.asc())
    ).all()
    unread = [
        message
        for message in messages
        if message.recipient_id == customer.id and not message.is_read
    ]
    for message in unread:
        message.is_read = True
    if unread:
        db.commit()
    return messages


@router.post(
    "/api/consignments/{consignment_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_customer_message_api(
    consignment_id: int,
    payload: MessageCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    customer = get_current_user(request, db)
    if customer.role != "customer":
        raise HTTPException(status_code=403, detail="Customer access is required.")
    consignment = get_customer_consignment(consignment_id, customer, db)
    message = send_customer_message(
        customer=customer,
        consignment=consignment,
        content=payload.message,
        db=db,
    )
    save_assistant_turn(
        customer=customer,
        consignment=consignment,
        question=payload.message,
        answer="Your message has been sent to CargoConnect staff.",
        db=db,
    )
    db.commit()
    db.refresh(message)
    return message


@router.post("/api/support/assistant", response_model=SupportAnswer)
def ask_support_assistant(
    payload: SupportQuestion,
    request: Request,
    db: Session = Depends(get_db),
):
    customer = get_current_user(request, db)
    if customer.role != "customer":
        raise HTTPException(status_code=403, detail="Customer access is required.")

    consignment = None
    if payload.consignment_id is not None:
        consignment = get_customer_consignment(payload.consignment_id, customer, db)

    answer, intent = answer_support_question(payload.question, consignment, db)
    forwarded_to_staff = False
    if intent == "needs_staff":
        if consignment is None:
            answer = "This needs help from our staff. Select one of your shipments above so I can attach your message to the right support conversation."
        else:
            send_customer_message(
                customer=customer,
                consignment=consignment,
                content=payload.question,
                db=db,
            )
            answer = "I’ve sent your message to the CargoConnect team. Staff can reply in this support conversation."
            forwarded_to_staff = True

    save_assistant_turn(
        customer=customer,
        consignment=consignment,
        question=payload.question,
        answer=answer,
        db=db,
    )
    db.commit()
    return SupportAnswer(
        answer=answer,
        forwarded_to_staff=forwarded_to_staff,
        consignment_id=consignment.id if consignment else None,
        intent=intent,
    )


@admin_api.get("/messages", response_model=list[AdminMessageResponse])
def admin_message_inbox(request: Request, db: Session = Depends(get_db)):
    admin = get_admin_user(request, db)
    db.execute(
        update(Message)
        .where(Message.recipient_id == admin.id, Message.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()

    sender = aliased(User)
    customer = aliased(User)
    rows = db.execute(
        select(Message, sender, Consignment, customer)
        .join(sender, Message.sender_id == sender.id)
        .join(Consignment, Message.consignment_id == Consignment.id)
        .join(customer, Consignment.customer_id == customer.id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(200)
    ).all()
    return [
        AdminMessageResponse(
            id=message.id,
            consignment_id=consignment.id,
            tracking_number=consignment.tracking_number,
            customer_name=customer.full_name,
            customer_email=customer.email,
            sender_id=message.sender_id,
            sender_name=sender.full_name,
            sender_role=sender.role,
            message=message.message,
            created_at=message.created_at,
            is_read=message.is_read,
        )
        for message, sender, consignment, customer in rows
    ]


@admin_api.post(
    "/messages/{message_id}/reply",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def reply_to_customer(
    message_id: int,
    payload: MessageCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    admin = get_admin_user(request, db)
    original = db.get(Message, message_id)
    if not original:
        raise HTTPException(status_code=404, detail="Support message not found.")

    consignment = db.get(Consignment, original.consignment_id)
    if not consignment:
        raise HTTPException(status_code=404, detail="Consignment not found.")
    has_customer_message = db.scalar(
        select(Message.id)
        .where(
            Message.consignment_id == consignment.id,
            Message.sender_id == consignment.customer_id,
        )
        .limit(1)
    )
    if not has_customer_message:
        raise HTTPException(status_code=403, detail="This conversation has no customer message.")

    original.is_read = True
    reply = Message(
        consignment_id=consignment.id,
        sender_id=admin.id,
        recipient_id=consignment.customer_id,
        message=payload.message,
    )
    db.add(reply)
    db.add(
        Notification(
            user_id=consignment.customer_id,
            consignment_id=consignment.id,
            title="Reply from CargoConnect support",
            message=f"Staff replied about {consignment.tracking_number}.",
        )
    )
    db.commit()
    db.refresh(reply)
    return reply


router.include_router(admin_api)
