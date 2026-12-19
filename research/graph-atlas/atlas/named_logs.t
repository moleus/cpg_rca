use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use NamedLogs qw(count_names source_sites categories);
use Test::More;
sub test {
    my ($line,@counts)=@_;
    is_deeply([count_names("MailUtil","org.test.MailUtil",[$line])],\@counts,$line);
}
test('12:25:04 ERROR org.test.MailUtil name',1,1,1);
test('INFO [worker-1] org.test.MailUtil$Inner - stopped',1,1,1);
test('ERROR org.test.Different - org.test.MailUtil: raised',1,1,0);
test('ERROR org.test.MailUtil.send operation',1,1,0);
test('INFO MailUtil',1,0,0);
test('WARN a.org.test.MailUtil',1,0,0);
test('WARN org.test.MailUtilExtra',0,0,0);
test('INFO object$MailUtil added',0,0,0);
test('INFO org.test.Different received org.test.MailUtil$Inner',1,1,0);
my $names=categories('INFO [worker] org.test.Other running','ERROR org.test.MailUtil thrown',
                     'WARN org.test.Unrelated payload org.test.MailUtil','ERROR other.MailUtil something');
my $code=<<'END';
package org.test;
class MailUtil {
    Logger sink = LoggerFactory.getLogger(MailUtil.class);
    String text="sink.error(e)";
    // sink.error(e)
    /* comment
       sink.error(e); */
    void f() {sink.warn(e);sink.error(e);}
    void g() {logger.error(e);}
    void h() {result.error(e);}
}
END
my @sites=source_sites($code,"MailUtil",$names);
is_deeply([map { [$_->[0],$_->[1],$_->[2],$_->[4]] } @sites],
    [['org.test.MailUtil','ERROR',8,1],['org.test.MailUtil','ERROR',9,0]],'type, site, level, owner and ambiguity');
is_deeply([source_sites($code,"MailUtil",categories('ERROR elsewhere.MailUtil thrown'))],[],'wrong package');
is_deeply([source_sites($code,"MailUtil",categories('INFO org.test.MailUtil thrown'))],[],'wrong level');
is_deeply([source_sites($code,"MailUtil",categories('ERROR example.Other org.test.MailUtil'))],[],'payload excluded');
is_deeply(categories('WARNING [main] org.test.MailUtil$Inner exit'),{'org.test.MailUtil'=>{WARN=>1}},'inner owner name');
done_testing();
