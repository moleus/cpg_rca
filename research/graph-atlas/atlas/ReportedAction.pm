package ReportedAction;
use strict;
use warnings;
use Exporter 'import';
our @EXPORT_OK=qw(messages coverage);
my %skip=map { $_=>1 } qw(and are can cannot could did does for from get has have into java not org set that the this was were with error exception failed failure unexpected expected while apache);
sub tokens {
    my ($s)=@_;
    $s=~s/([A-Z]+)([A-Z][a-z])/$1 $2/g;
    $s=~s/([a-z])([A-Z])/$1 $2/g;
    my %words;
    for my $word (lc($s)=~/([a-z]{3,})/g) {
        next if $skip{$word};
        $words{$word}=1;
    }
    return \%words;
}
sub messages {
    my ($desc)=@_;
    my @out;
    for my $s (split /\R/,$desc//'') {
        next unless $s=~/^\s*(?:Caused by:\s*|Suppressed:\s*|Exception in thread "[^"]+"\s*)?(?:[\w\$]+\.)+[\w\$]*(?:Exception|Error|Throwable):\s+(.+)\z/;
        my $body=$1;
        $body=~s/\s+at\s+[\w.\$]+\s*\(.*//;
        $body=~s/\b(?:[\w\$]+\.){2,}[\w\$]+//g;
        $body=~s{[A-Za-z]+://[^\s'"]+}{}g;
        my $plain=tokens($body);
        next if keys(%$plain)<2;
        my %forms=%$plain;
        for my $w (keys %$plain) {
            if ($w=~/^([a-z]{3,})(ed|ing)$/) {
                $forms{$1}=$forms{$1.'e'}=1;
            }
            $forms{$1.$2}=1 if $w=~/^([a-z]{2,})([bdgmnprst])\2(?:ed|ing)$/;
            $forms{$1}=1 if $w=~/^([a-z]{3,})s$/;
            $forms{$1.'y'}=1 if $w=~/^([a-z]{3,})ies$/;
        }
        push @out,[$plain,\%forms];
    }
    return \@out;
}
sub coverage {
    my ($m,$msg)=@_;
    return 0 unless @$msg;
    my $words=tokens($m);
    my @t=keys %$words;
    return 0 if @t<2;
    my $match=0;
    for my $line (@$msg) {
        next if grep { !$line->[1]{$_} } @t;
        return 2 unless grep { !$line->[0]{$_} } @t;
        $match=1;
    }
    return $match;
}
1;
