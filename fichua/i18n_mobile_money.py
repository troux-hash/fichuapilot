"""French, Chinese and Portuguese for the mobile money lines of 15 Dec 2026: why a payment can't start or didn't go
through, and what happens when it comes through after the room's hold ran out (services/mobile_money.py).

They join the tables in i18n.py exactly as if they were in fr.py, zh.py and pt.py, where they belong (docs/VOICE.md,
rule 12): they wait here only because other work on those three files was in flight that day. Move them there, under
"Mobile money through PawaPay", once it has landed, and delete this file.
"""
from __future__ import annotations

FR: dict[str, str] = {
    "Another payment is still waiting on that phone. Finish or cancel it, then try again.":
        "Un autre paiement attend encore sur ce téléphone. Terminez-le ou annulez-le, puis réessayez.",
    "This account can’t make the payment. Your network can tell you why.":
        "Ce compte ne peut pas effectuer ce paiement. Votre opérateur peut vous dire pourquoi.",
    "This booking can’t be paid any more.": "Cette réservation ne peut plus être payée.",
    "Mobile money isn’t available for this place yet.": "Le mobile money n’est pas encore disponible pour ce lieu.",
    "This amount is more than mobile money can take in one payment. Pay by card instead.":
        "Ce montant dépasse ce que le mobile money accepte en un seul paiement. Payez plutôt par carte.",
    "Mobile money isn’t taking payments right now. Try again later, or pay by card.":
        "Le mobile money n’accepte pas de paiements pour le moment. Réessayez plus tard, ou payez par carte.",
    "PawaPay couldn’t open the payment page. Try again, or pay by card.":
        "PawaPay n’a pas pu ouvrir la page de paiement. Réessayez, ou payez par carte.",
    "We couldn’t reach PawaPay. Try again in a moment.": "Nous n’avons pas pu joindre PawaPay. Réessayez dans un instant.",
    "We couldn’t start your refund, so your booking isn’t cancelled yet. Contact us and we’ll sort it out.":
        "Nous n’avons pas pu lancer votre remboursement : votre réservation n’est donc pas encore annulée. "
        "Contactez-nous et nous nous en occupons.",
    "Your last try didn’t go through, and nothing was taken. You can try again on the payment page.":
        "Votre dernière tentative n’a pas abouti et rien n’a été débité. Vous pouvez réessayer sur la page de paiement.",
    "Your mobile money payment is still being confirmed. If it goes through and the room is still free, we’ll confirm "
    "your booking. If not, we’ll send the money straight back. This page updates by itself.":
        "Votre paiement mobile money est encore en cours de confirmation. S’il aboutit et que la chambre est toujours "
        "libre, nous confirmerons votre réservation. Sinon, nous vous renverrons l’argent aussitôt. Cette page se met "
        "à jour toute seule.",
    "Your payment came through after the room was released, and the room has been booked since. We’re sending the "
    "money back to your mobile money account. It usually arrives within minutes.":
        "Votre paiement est arrivé après la libération de la chambre, et la chambre a été réservée depuis. Nous "
        "renvoyons l’argent sur votre compte mobile money. Il arrive en général en quelques minutes.",
}

ZH: dict[str, str] = {
    "Another payment is still waiting on that phone. Finish or cancel it, then try again.":
        "该手机上还有一笔付款在等待处理。请先完成或取消它，然后再试一次。",
    "This account can’t make the payment. Your network can tell you why.": "该账户无法完成这笔付款，您的运营商可以告诉您原因。",
    "This booking can’t be paid any more.": "这笔预订已无法付款。",
    "Mobile money isn’t available for this place yet.": "此住处暂不支持移动钱包付款。",
    "This amount is more than mobile money can take in one payment. Pay by card instead.":
        "该金额超过移动钱包单笔付款的上限，请改用银行卡支付。",
    "Mobile money isn’t taking payments right now. Try again later, or pay by card.":
        "移动钱包目前无法收款。请稍后再试，或使用银行卡支付。",
    "PawaPay couldn’t open the payment page. Try again, or pay by card.": "PawaPay 无法打开付款页面。请重试，或使用银行卡支付。",
    "We couldn’t reach PawaPay. Try again in a moment.": "我们暂时无法连接 PawaPay，请稍后再试。",
    "We couldn’t start your refund, so your booking isn’t cancelled yet. Contact us and we’ll sort it out.":
        "我们无法发起退款，因此您的预订尚未取消。请联系我们，我们会为您处理。",
    "Your last try didn’t go through, and nothing was taken. You can try again on the payment page.":
        "您上一次尝试未成功，未扣任何款项。您可以在付款页面上重试。",
    "Your mobile money payment is still being confirmed. If it goes through and the room is still free, we’ll confirm "
    "your booking. If not, we’ll send the money straight back. This page updates by itself.":
        "您的移动钱包付款仍在确认中。如果付款成功且房间仍然空闲，我们会确认您的预订；否则会立即把钱退还给您。本页面会自动更新。",
    "Your payment came through after the room was released, and the room has been booked since. We’re sending the "
    "money back to your mobile money account. It usually arrives within minutes.":
        "您的付款在房间释放后才到账，而该房间已被他人预订。我们正在把款项退回您的移动钱包账户，通常几分钟内到账。",
}

PT: dict[str, str] = {
    "Another payment is still waiting on that phone. Finish or cancel it, then try again.":
        "Outro pagamento ainda está aguardando nesse celular. Conclua ou cancele esse pagamento e tente de novo.",
    "This account can’t make the payment. Your network can tell you why.":
        "Essa conta não pode fazer o pagamento. Sua operadora pode explicar o motivo.",
    "This booking can’t be paid any more.": "Esta reserva não pode mais ser paga.",
    "Mobile money isn’t available for this place yet.": "A carteira digital ainda não está disponível para esta acomodação.",
    "This amount is more than mobile money can take in one payment. Pay by card instead.":
        "Esse valor é maior do que a carteira digital aceita em um único pagamento. Pague com cartão.",
    "Mobile money isn’t taking payments right now. Try again later, or pay by card.":
        "A carteira digital não está aceitando pagamentos agora. Tente mais tarde ou pague com cartão.",
    "PawaPay couldn’t open the payment page. Try again, or pay by card.":
        "A PawaPay não conseguiu abrir a página de pagamento. Tente de novo ou pague com cartão.",
    "We couldn’t reach PawaPay. Try again in a moment.": "Não conseguimos falar com a PawaPay. Tente de novo em um instante.",
    "We couldn’t start your refund, so your booking isn’t cancelled yet. Contact us and we’ll sort it out.":
        "Não conseguimos iniciar seu reembolso, então sua reserva ainda não foi cancelada. Fale com a gente e "
        "resolvemos isso.",
    "Your last try didn’t go through, and nothing was taken. You can try again on the payment page.":
        "Sua última tentativa não foi concluída e nada foi cobrado. Você pode tentar de novo na página de pagamento.",
    "Your mobile money payment is still being confirmed. If it goes through and the room is still free, we’ll confirm "
    "your booking. If not, we’ll send the money straight back. This page updates by itself.":
        "Seu pagamento por carteira digital ainda está sendo confirmado. Se for concluído e o quarto ainda estiver "
        "livre, confirmaremos sua reserva. Se não, devolveremos o dinheiro na hora. Esta página se atualiza sozinha.",
    "Your payment came through after the room was released, and the room has been booked since. We’re sending the "
    "money back to your mobile money account. It usually arrives within minutes.":
        "Seu pagamento chegou depois que o quarto foi liberado, e o quarto já foi reservado. Estamos devolvendo o "
        "dinheiro para sua conta de carteira digital. Costuma chegar em poucos minutos.",
}
