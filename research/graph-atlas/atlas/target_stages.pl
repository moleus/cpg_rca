use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum0);

sub flag {return $_[0]?1:0}
sub hit {return flag($_[0]>0 && $_[0]<=10)}
sub depth {
    my $name=shift;
    my @d=grep {$_>0} map {$_->{$name}} @_;
    return @d? min(@d) : -1;
}

sub inspect {
    my ($wave,$table)=@_;
    my $next=$wave eq 'twentysecond';
    my $new=$next || $wave eq 'twentyfirst';
    die 'intake' unless $new || $wave eq 'twentieth';
    my $n=$next?10:$new?178:39;
    my @orders=qw(registered distant);
    push @orders,qw(soft qualified writers shifted state) if $wave eq 'twentyfirst';
    push @orders,qw(contract rotated specific commonShift common) if $next;
    my $comparison=$next?'distant':'registered';
    my $model=$orders[-1];
    my $root="whole/results/$wave";
    my $family=index_by("results/$wave-families.csv",'repo');
    my $overlap=index_by("results/$wave-overlap.csv",'issue');
    my $contacts=index_by("results/$wave-contacts.csv",'issue');
    my $audit=index_by("$root/all-audit.csv",'issue');
    my $prior=index_by("$root/prior-audit.csv",'issue');
    my $receipts=index_by("$root/receipts.csv",qw(issue model));
    my $cases=index_by("$root/evaluation/cases.csv",'issue');
    die "$wave coverage" if grep {keys(%$_)!=$n} ($audit,$prior,$cases,$overlap,$contacts);
    die "$wave orders" unless keys(%$receipts)==$n*@orders;
    my (%targets,%seen);
    for my $t (rows("$root/evaluation/edits.csv")) {
        my $k=$t->{issue};
        die 'id' unless $cases->{$k} && !$seen{$k}{$t->{id}}++;
        push @{$targets{$k}},$t;
    }
    my @summary;
    for my $k (sort keys %$cases) {
        my ($r,$a,$p,$o)=map {$_->{$k}} ($cases,$audit,$prior,$overlap);
        my $repo=$r->{repo};
        my $f=$family->{$repo};
        die "$k project" if !$f || grep {!$_ || $_->{repo} ne $repo} ($a,$p,$o);
        die "$k graph" if grep {$a->{$_} ne $p->{$_}}
            qw(built parsed digest manifest declarations nodes edges gold mapped pool declared_targets target_expr);
        die "$k ledger" if grep {$a->{$_} ne $r->{$_}}
            qw(mapped pool old_pool unmatched hard_pool hard_targets hard gold retrieved declared_targets target_expr);
        die "$k pool" unless $a->{built} && $a->{pool}==$a->{declarations}+$a->{unmatched} &&
            $a->{pool}==$a->{prior}+$a->{added} && $a->{prior}==$a->{old_pool};
        my @e=@{$targets{$k}||[]};
        my @decl=grep {$_->{id}=~/^\d+$/} @e;
        my $call=depth('deep_bothcall',@e);
        my $data=depth('deep_receiver',@e);
        my $clean=flag(!grep {length $o->{$_}} qw(raw words source));
        my $repeat=flag(grep {length $o->{$_}} qw(within_raw within_words within_source));
        my $primary=flag($clean && $a->{strict} && !$a->{frame_gold});
        my $hard=flag($primary && ($call<0 || $call>=3));
        my $panel=flag($hard && $f->{audited_separate} && (!$new || !$repeat));
        my $c=$contacts->{$k};
        my $unanchored=flag(!$a->{logMethods} && !$a->{frameMethods});
        die "$k roots" if $c->{repo} ne $repo || $c->{separate}!=$r->{audited} ||
            $unanchored!=flag(!$c->{logger} && !$c->{stack}) || ($primary && !$c->{logger});
        die "$k selection" unless $clean==$r->{clean} && $primary==$r->{primary} &&
            $r->{audited}==$f->{audited_separate} && $r->{unique}==flag($primary && !$repeat) &&
            $hard==$r->{difficulty} && $panel==$r->{panel};
        die "$k targets" unless @e==$a->{mapped} && @decl==$a->{declared_targets} &&
            @e<=$a->{gold} && $a->{declared_targets}<=$a->{target_file} && $a->{target_expr}<=@decl &&
            $a->{hard_targets}<=$a->{retrieved} && $a->{hard_targets}<=$a->{receiver_targets};
        my %ids;
        for my $t (@decl) {
            die "$k declaration" unless $t->{id}>0 && $t->{id}<=$a->{declarations};
            $ids{$t->{id}}=1;
        }
        die "$k duplicate" unless keys(%ids)==@decl;
        die "$k depth" unless $call==$r->{deep_bothcall} && $data==$r->{deep_receiver};
        my %d=(issue=>$k,repo=>$repo,primary=>$panel,audited=>$r->{audited},clean=>$clean,repeat=>$repeat,
            remote=>$primary,difficult=>$hard,outside=>$r->{outside},far=>flag($call>=3),disconnected=>flag($call<0),
            unanchored=>$unanchored,anchored=>1-$unanchored,
            files=>$a->{parsed},methods=>$a->{declarations},pool=>$r->{pool},gold=>$a->{gold},file=>$a->{target_file},
            declared=>scalar @decl,expr=>$a->{target_expr},old=>$a->{retrieved},mapped=>scalar @e,
            limited=>$a->{hard_targets},root=>0,callOnly=>0,dataOnly=>0,both=>0,neither=>0,
            call=>0,data=>0,short=>0,priorShort=>$p->{receiver_targets},stack=>0);
        for my $t (@e) {
            my $c=$t->{deep_bothcall}>0;
            my $v=$t->{deep_receiver}>0;
            my $route=$t->{role}?'root':$c?($v?'both':'callOnly'):($v?'dataOnly':'neither');
            $d{$route}++;
            $d{call}++ if $c;
            $d{data}++ if $v;
            $d{short}++ if $v && $t->{deep_receiver}<=24;
            $d{stack}++ if $t->{stack_only}>0;
        }
        die "$k paths" unless $d{data}==$a->{deep_receiver_targets} && $d{call}==$a->{deep_bothcall_targets} &&
            $d{short}==$a->{receiver_targets} && $d{short}>=$d{priorShort} &&
            sum0(@d{qw(root both dataOnly callOnly neither)})==@e;
        my $ref=$receipts->{"$k/registered"};
        for my $name (@orders) {
            my $rec=$receipts->{"$k/$name"};
            die "$k roster" if !$rec || $rec->{pool}!=$a->{pool} ||
                grep {$rec->{$_} ne $ref->{$_}} qw(candidate_order distances methods);
            my $rank=@e ? min(map {$_->{$name}} @e) : 0;
            die "$k $name rank" if $rank!=$r->{$name} || hit($rank)!=$r->{$name.'_hit'} ||
                $rank!=$r->{$name.'_ahead'}+$r->{$name.'_ties'} ||
                grep {$_->{$name}<=0 || $_->{$name}>$a->{pool}} @e;
            $d{$name}=hit($rank);
        }
        $d{gain}=flag($d{$model} && !$d{$comparison});
        $d{loss}=flag(!$d{$model} && $d{$comparison});
        $d{anyOrder}=flag(grep {$d{$_}} @orders);
        $d{bestOrData}=flag($d{anyOrder} || $d{data});
        $d{bestOrEither}=flag($d{bestOrData} || $d{call});
        push @summary,\%d;
    }
    my @attrs=qw(audited clean repeat remote difficult primary outside far disconnected unanchored anchored);
    my @stages=qw(gold file declared expr old mapped limited root callOnly dataOnly both neither call data short priorShort stack);
    my @hits=(@orders,qw(gain loss anyOrder bestOrData bestOrEither));
    if ($table eq 'detail') {
        my @cols=(qw(issue repo),@attrs,qw(files methods pool),@stages,@hits);
        print join(',',@cols),"\n";
        print join(',',@$_{@cols}),"\n" for @summary;
        return;
    }
    die 'table' unless $table eq 'summary';
    print join(',',qw(group reports projects need files methods pool),@stages,(map {$_.'Cases'} @stages),@hits),"\n";
    for my $g(qw(intake anchored unanchored audited audited_anchored audited_unanchored audited_remote difficult primary primary_far primary_disconnected primary_outside primary_no_root)) {
        my @list=grep {my $r=$_; $g eq 'intake' ||
            ($g eq 'primary_no_root'? $r->{primary} && !$r->{root} : !(grep {!$r->{$_}} split /_/,$g))} @summary;
        my %repos=map {$_->{repo}=>1} @list;
        my @fields=map {my $f=$_; sum0(map {$_->{$f}} @list)} (qw(files methods pool),@stages);
        my @counts=map {my $f=$_; scalar grep {$_->{$f}} @list} (@stages,@hits);
        print join(',',$g,scalar @list,scalar keys %repos,(@list?int((4*@list+4)/5):''),@fields,@counts),"\n";
    }
}
inspect(@ARGV) unless caller;
1;
