// SPDX-License-Identifier: GPL-3.0-only

#include <KLocalization>
#include <KLocalizedQmlContext>
#include <KLocalizedString>
#include <QQmlEngine>

extern "C" Q_DECL_EXPORT void kruiser_set_translation_domain(
    const char *domain)
{
    KLocalizedString::setApplicationDomain(domain);
}

extern "C" Q_DECL_EXPORT QObject *kruiser_setup_localized_context(
    QQmlEngine *engine,
    const char *domain)
{
    auto *context = KLocalization::setupLocalizedContext(engine);
    context->setTranslationDomain(QString::fromUtf8(domain));
    return context;
}
